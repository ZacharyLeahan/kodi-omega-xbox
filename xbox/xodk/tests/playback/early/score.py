# SPDX-License-Identifier: GPL-2.0-or-later
"""Audit matched in-memory H.264 sweeps from one Xbox diagnostic executable."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean, median
import struct

LABELS = ('old', 'quiet', 'early_y', 'early_all', 'early_unique', 'hybrid')
SOURCES = {'Y72024fast': 24, 'Y72025fast': 25, 'Lh2420': 24, 'Lb2420': 24}
TSC_PER_MS = 733333.333333


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def read(path, legacy):
    info = json.loads(path.read_text(encoding='utf-8-sig'))
    source = info['source']
    require(source in SOURCES, 'unexpected source')
    data = path.with_suffix('.bin').read_bytes()
    n, rendered, _, _ = struct.unpack_from('<4I', data)
    require(16 + n * 32 == len(data) and rendered == 0, 'bad trace length or app trace')
    rows = info['rows']
    require(rows and len(rows) == len(info['order']), 'incomplete run')
    signed = int(info['checked'])
    require(signed in (0, 1), 'invalid signature flag')
    require(len({r['sig'] for r in rows}) == 1, 'visible signatures differ')
    if not signed:
        require(rows[0]['sig'] == 0x31415926, 'unexpected visible hashing in timed run')
    offset, reference = 16, None
    results = []
    for index, row in enumerate(rows):
        size, mask = row['packets'], row['mask']
        require(size == row['decoded'] and 0 < size <= 1100, 'incomplete decode')
        require(row['done'] and not row['fallback'] and row['refs'] == size, 'surface fallback')
        require(row['mode'] == rows[0]['mode'] and (not source.startswith('Y') or row['mode']==48), 'loop filter mode changed')
        require(mask == int(info['order'][index], 16) == row['selected'], 'dispatch error')
        if not legacy:
            require(0 <= mask <= 5, 'invalid AVC selector')
        end = offset + (size + 1) * 32
        records = list(struct.iter_unpack('<4i4I', data[offset:end]))
        offset = end
        inputs = records[:-1]
        require(records[-1][:2] == (-1, 0) and records[-1][-1] == size, 'missing drain')
        require(sum(item[1] for item in inputs) == row['bytes'], 'wrong compressed size')
        signature = hashlib.sha256(b''.join(struct.pack('<ii', *item[:2]) for item in inputs)).hexdigest()
        encoded = '' if legacy else struct.pack('<8I', *(row[f'h{k}'] for k in range(8))).hex()
        identity = (signature, encoded, tuple((r[2], r[3], r[7]) for r in records))
        if reference is None:
            reference = identity
        require(identity == reference, 'input bytes, PTS, output type or frame counts differ')
        types = {r[2]:r[3] for r in records if r[3]}
        require(len(types) == size and len({r[0] for r in inputs}) == size, 'duplicate or missing PTS')
        kinds = [types[r[0]] for r in inputs]
        require(set(kinds) <= {1, 2, 3}, 'unexpected picture type')
        elapsed = [r[6] / TSC_PER_MS for r in inputs]
        drain = records[-1][6] / TSC_PER_MS
        timed = sum(elapsed) + drain
        require(abs(timed - row['wall']) < max(8, row['wall'] * .03), 'wall and timer diverged')
        label = str(mask) if legacy else LABELS[mask]
        summary = dict(source=source, run=index, variant=label, packets=size,
                       wall_ms=row['wall'], tsc_ms=round(timed, 3), drain_ms=round(drain, 3),
                       ticks=row['ticks'], idle=row['idle'], end_free_kib=row['free'], loop_filter=row['mode'],
                       checked=signed, pixel_signature=row['sig'] if signed else '',
                       pts_size_sha256=signature, stream_sha256=encoded)
        results.append((summary, kinds, elapsed))
    require(offset == len(data), 'unexpected trailing marker records')
    return results


def compare(results):
    first, kinds, _ = results[0]
    if first['checked']:
        return
    source, size = first['source'], first['packets']
    fps = SOURCES[source]
    phases = [(0, size)]
    if size >= 1100:
        phases += [(0, 553), (553, 1017), (600, 951), (720, 820)] if fps == 24 else [(0, 550), (648, 1100)]
    order = list(dict.fromkeys(row['variant'] for row, _, _ in results))
    control = 'old' if 'old' in order else '0'
    require(control in order, 'missing control')
    for a, b in phases:
        for kind in range(4):
            take = [i for i in range(a, b) if not kind or kinds[i] == kind]
            if not take:
                continue
            def trials(variant):
                return [[ts[i] for i in take] for row, _, ts in results if row['variant'] == variant]
            baseline = trials(control)
            baseline_ms = mean(map(sum, baseline))
            for variant in order:
                runs = trials(variant)
                times = [sum(x) for x in runs]
                avg = mean(times)
                saved = [mean(x) - mean(y) for x, y in zip(zip(*baseline), zip(*runs))]
                yield dict(source=source, start=a, end_exclusive=b, picture=('all','I','P','B')[kind],
                           count=len(take), variant=variant, repetitions=len(runs),
                           avg_ms=round(avg, 3), min_ms=round(min(times), 3), max_ms=round(max(times), 3),
                           throughput_gain_pct=round(100 * (baseline_ms / avg - 1), 3),
                           saved_ms=round(baseline_ms - avg, 3),
                           median_packet_saved_us=round(1000 * median(saved), 2),
                           faster_packets=sum(t > 0 for t in saved),
                           decoder_excess_ms=round(avg - 1000 * len(take) / fps, 3) if not kind else '')


def emit(path, rows):
    if rows:
        with path.open('x', newline='') as f:
            out = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
            out.writeheader()
            out.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', type=Path, nargs='+', help='Run JSON beside matching .bin')
    parser.add_argument('--out', type=Path, required=True, help='New empty output directory')
    parser.add_argument('--legacy', action='store_true', help='Historical p3 control check, no SHA of stream')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    require(not any(args.out.iterdir()), 'choose a new directory')
    for index, path in enumerate(args.files):
        data = read(path, args.legacy)
        first = data[0][0]
        name = f"{index + 1:02d}-{first['source']}"
        emit(args.out / f'{name}-passes.csv', [row for row, _, _ in data])
        phases = list(compare(data))
        emit(args.out / f'{name}-phases.csv', phases)
        print(name, len(data), 'passes, input', first['stream_sha256'] or first['pts_size_sha256'])
        if first['checked']:
            print('Matching visible 32-bit check', first['pixel_signature'])
        for row in phases:
            if row['picture'] == 'all' and row['start'] == 0 and row['count'] == first['packets']:
                print(row['variant'], row['avg_ms'], 'ms', row['throughput_gain_pct'], '%')


if __name__ == '__main__':
    main()
