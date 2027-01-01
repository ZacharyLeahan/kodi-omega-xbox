#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Score a complete numbered film. Keep delivery, clock progress and capture integrity distinct."""
import argparse
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'labels'))
from pairdigits import compare, packet_times, require


def score(times, starts):
    require(len(starts) >= 4 and starts[0][1] == 0 and starts[-1][1] == 19036, 'incomplete coverage')
    require(all(a[1] < b[1] for a, b in zip(starts, starts[1:])), 'nonmonotonic observations')
    require(all(0 <= a[0] < b[0] < len(times) for a, b in zip(starts, starts[1:])), 'bad sample indices')
    # As in pairdigits, the first onset may precede recording and the last hold is clipped.
    spans = [(times[j] - times[i], a, b) for (i, a), (j, b) in zip(starts[1:], starts[2:])]
    elapsed = times[starts[-1][0]] - times[starts[1][0]]
    source = (starts[-1][1] - starts[1][1]) / 30
    # An elapsed time of two ticks across a jump still lost at least one picture.
    ideal = sum(b == a + 1 and abs(d - 1/30) <= .002 for d, a, b in spans)
    return dict(delivery_pct=round(len(starts) / 19037 * 100, 5),
                missing=19037 - len(starts), receiver_span_s=round(elapsed, 5),
                source_span_s=round(source, 5), source_speed=round(source / elapsed, 6),
                ideal=ideal, ideal_pct=round(100 * ideal / len(spans), 5),
                holds_ge_100ms=sum(d >= .0995 for d, _, _ in spans),
                worst_at_source_s=round(max(spans)[1] / 30, 3))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('labels', type=Path)
    cli.add_argument('capture', type=Path)
    cli.add_argument('--out', type=Path, required=True)
    args = cli.parse_args()
    base = compare(args.labels, args.capture, None)
    require(base['unreadable_inside'] == 0, 'ambiguous interior samples')
    require(base['capture_min_ms'] > 15 and base['capture_max_ms'] < 18, 'camera timing')
    times, _, _, _ = packet_times(args.capture)
    with (args.labels / (args.capture.stem + '.csv')).open() as f:
        observations = [(int(r['sample']), int(r['read'])) for r in csv.DictReader(f)
                        if int(r['accepted'])]
    starts = [observations[0]] + [b for a, b in zip(observations, observations[1:]) if a[1] != b[1]]
    result = dict(base, **score(times, starts))
    with args.out.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(result), lineterminator='\n')
        writer.writeheader()
        writer.writerow(result)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
