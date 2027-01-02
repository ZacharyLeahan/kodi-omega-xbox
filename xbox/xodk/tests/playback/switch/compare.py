# SPDX-License-Identifier: GPL-2.0-or-later
"Compare two saved switch-test cases without interpreting emulator timing as Xbox speed."
import argparse
import json
from pathlib import Path

from audit import read


def report(case, route, cycles):
    with (case / 'case.json').open() as f:
        guest = json.load(f)
    with (case / 'title.json').open() as f:
        title = json.load(f)
    result = read(case, route, cycles)
    return dict(ram=guest['ram_MiB'], limited=title['limit64mb'], xbe=title['sha256'],
                snapshot=guest['snapshot_sha256'], route=route, expected=cycles, **result)


def compare(reference, candidate):
    keys = ('ram', 'limited', 'snapshot', 'route', 'expected')
    if any(reference.get(k) is None or reference[k] != candidate.get(k) for k in keys):
        return {'comparison': 'unverified', 'reason': 'mismatched guest or workload'}
    if reference['status'] != 'completed':
        return {'comparison': 'unverified', 'reason': 'missing passing control'}
    if candidate['status'] == 'failed':
        return {'comparison': 'regression', 'reason': 'player failure'}
    if candidate['status'] != 'completed':
        return {'comparison': 'unverified', 'reason': 'incomplete candidate evidence'}
    if 'v' in reference['route'] or 'l' in reference['route']:
        if reference['peak_reported_underruns'] != 0:
            return {'comparison': 'unverified', 'reason': 'control audio not established'}
        if candidate['peak_reported_underruns'] is None:
            return {'comparison': 'unverified', 'reason': 'missing candidate counters'}
        if candidate['peak_reported_underruns'] > 0:
            return {'comparison': 'regression', 'reason': 'new reported underruns'}
    return {'comparison': 'completed',
            'min_sample_delta_kib': candidate['min_sample_kib'] - reference['min_sample_kib'],
            'final_delta_kib': candidate['settled_kib'][-1] - reference['settled_kib'][-1]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('route')
    parser.add_argument('cycles', type=int)
    args = parser.parse_args()
    try:
        old = report(args.reference, args.route, args.cycles)
        new = report(args.candidate, args.route, args.cycles)
        result = compare(old, new)
    except (OSError, KeyError, ValueError, TypeError) as error:
        result = dict(comparison='unverified', reason=type(error).__name__)
    print(json.dumps(result))
    raise SystemExit({'completed': 0, 'regression': 1, 'unverified': 2}[result['comparison']])
