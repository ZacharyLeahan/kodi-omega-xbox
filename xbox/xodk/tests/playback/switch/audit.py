# SPDX-License-Identifier: GPL-2.0-or-later
"Audit the events and player log from one xemu boot. Never submit raw logs."
import argparse
import json
from pathlib import Path
import re


def audit(events, log, route, count):
    if count < 1 or not re.fullmatch('v?m?f?l?', route) or not route:
        raise ValueError('invalid route or count')
    failures = re.findall(r'cannot start decoder|audio device failed|audio initialization failed|'
                          r"couldn't create (?:audio|decoder) thread|out of memory|"
                          r'insufficient memory for artwork|allocation failed', log, re.I)
    results = {'status': 'unverified', 'cycles': 0, 'failures': failures}
    if failures:
        results['status'] = 'failed'
    cycles = []
    pending = []
    for event in events:
        pending.append(event)
        if (event['phase'] == 'settled' and event['state'] == 'idle'
                and event['window'] == 'home'):
            cycles.append(pending)
            pending = []
    results['cycles'] = len(cycles)
    results['settled_kib'] = [rows[-1]['free'] // 1024 for rows in cycles]
    if events:
        results['min_sample_kib'] = min(e['free'] for e in events) // 1024
    if pending or len(cycles) != count:
        return results
    checkpoints = re.findall(r'MP4 wall=\d+ms media=(\d+)ms decoded=(\d+) presented=(\d+) '
                             r'samples=(\d+) underruns=(\d+)', log)
    results['peak_reported_underruns'] = max((int(c[-1]) for c in checkpoints), default=None)
    # Split by player opens so that several checkpoints for the first movie
    # cannot conceal a missing large-file decoder report.
    opens = log.split('Xbox movie open: ')[1:]
    if len(opens) != count * sum(dict(v=1, m=2, f=4, l=1)[c] for c in route):
        return results
    parts = iter(opens)
    for cycle in cycles:
        if cycle[-1]['state'] != 'idle' or cycle[-1]['window'] != 'home':
            return results
        for c in route:
            name = dict(v='http', m='mp3', f='flac', l='large')[c]
            steps = {e['phase'].split('.')[1]: e for e in cycle if e['phase'].startswith(name + '.')}
            ending = steps.get('eof' if c == 'f' else 'stop', {})
            if ending.get('state') != 'idle' or ending.get('window') != 'home':
                return results
            if c in 'vl':
                segment = next(parts)
                if not all(k in steps for k in ('before', 'open', 'advance', 'continued')):
                    return results
                if not 0 < steps['open']['pos'] < steps['advance']['pos'] < steps['continued']['pos']:
                    return results
                if not re.search(r'MP4 wall=\d+ms media=[1-9]\d*ms decoded=[1-9]\d* '
                                 r'presented=[1-9]\d* samples=[1-9]\d* underruns=\d+', segment):
                    return results
            else:
                if c == 'f':
                    if not all(k in steps for k in ('seek', 'seek_progress', 'next', 'previous', 'near_end')):
                        return results
                    seek = steps['seek']
                    if not (8 <= seek['pos'] <= 12 and
                            steps['seek_progress']['pos'] >= seek['pos'] + .5 and
                            steps['next'].get('signal') == 'Signal 2' and
                            steps['previous'].get('signal') == 'Signal 1' and
                            steps['near_end'].get('signal') == 'Signal 2' and
                            steps['near_end']['pos'] >= 15):
                        return results
                    next(parts)
                    next(parts)
                if not all(k in steps for k in ('first', 'second', 'second_progress')):
                    return results
                if steps['first'].get('signal') != 'Signal 1' or steps['second'].get('signal') != 'Signal 2':
                    return results
                if f'Xbox {name} playback finished at PCM frame 793800' not in next(parts):
                    return results
                second = re.search(fr'Xbox {name} playback finished at PCM frame (\d+)', next(parts))
                if not second or int(second[1]) < (793800 if c == 'f' else 1):
                    return results
    results['playback_complete'] = True
    results['status'] = 'failed' if failures else 'completed'
    return results


def read(case, route, count):
    journal = case / 'events.jsonl'
    log = case / 'kodi.log'
    text = log.read_text(errors='replace') if log.exists() else ''
    try:
        events = [json.loads(line) for line in journal.read_text().splitlines()] if journal.exists() else []
        return audit(events, text, route, count)
    except (json.JSONDecodeError, UnicodeError, KeyError, TypeError, AttributeError, IndexError):
        # A guest or host interruption can leave a partial record. Still
        # check the log for positive failure evidence.
        result = audit([], text, route, count)
        result['journal_error'] = True
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path)
    parser.add_argument('route', help='v HTTP, m MP3, f FLAC controls, l large AVI, e.g. vml')
    parser.add_argument('cycles', type=int)
    args = parser.parse_args()
    result = read(args.case, args.route, args.cycles)
    print(json.dumps(result))
    raise SystemExit({'completed': 0, 'failed': 1, 'unverified': 2}[result['status']])
