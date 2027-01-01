#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Audit an isolated lifecycle trace. Guest controls and input hashes remain separate."""
import argparse
import csv
import json
from pathlib import Path


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit(path, tests, mode, no_empty):
    with Path(__file__).with_name('fixtures.csv').open(newline='') as f:
        sources = {r['alias']: r for r in csv.DictReader(f)}
    groups = [[]]
    for line in path.read_text().splitlines():
        tick, thread, owner, event, a, b = line.split()
        if event == 'open+':
            groups.append([])
        groups[-1].append((event, (int(a), int(b))))
    pre = dict(groups.pop(0))
    require(pre['display'] == (720, 480), 'Expected SD output')
    require(pre['ram.query'] == (0, 32768 if mode == 'guard128' else 16384), 'Unexpected memory')
    require(len(groups) == len(tests), 'Wrong number of opens')
    print('Test,decoded,handed_off,free_low_KiB,empty_edges,seek_pairs_ms')
    for label, events in zip(tests, groups):
        alias, action = label.split('-')
        source = sources[alias]
        def values(event):
            return [value for tag, value in events if tag == event]
        def one(event):
            result = values(event)
            require(len(result) == 1, label + ' count of ' + event)
            return result[0]
        for tag in ('worker', 'gpu.upload', 'gpu.fence', 'gpu.release', 'destroy.audio',
                    'bookmark', 'movie.destroy', 'format.close', 'audio.free', 'video.free'):
            one(tag + '+')
            one(tag + '-')
        shape = (int(source['width']), int(source['height']))
        require(one('gpu.upload+') == shape and one('gpu.upload-')[0] == 1, label + ' upload')
        require(one('run.return')[0] == 1 and not values('ram.videoFAIL'), label + ' decode')
        require(one('ram.late.overflow') == (0, 0), label + ' discarded frames')
        if mode in ('combined', 'checksum'):
            new, released = one('pool.new.release')
            require(0 < new == released, label + ' release')
            require(one('pool.get.default')[1] == one('pool.errors')[0] == 0, label + ' pool')
            require(0 < one('ram.lead.peak')[0] <= 16, label + ' packet count')
        if mode == 'guard128':
            require(not values('pool.new.release') and one('ram.lead.peak') == (0, 0),
                    label + ' bypass')
        draws = values('seek.draw')
        require([x for x, _ in values('seek+')] == [x for x, _ in draws], label + ' missed seek')
        require(all(abs(d - r) <= 50 for r, d in draws), label + ' seek PTS')
        if action in ('stop', 'paused', 'save', 'load'):
            require(len(draws) >= {'stop': 1, 'paused': 2, 'save': 3, 'load': 2}[action],
                    label + ' missing control')
        decoded, shown = one('ram.decoded.shown')
        if action == 'eof':
            require(one('run.return')[1] == 0 and one('frames') == (0, 0), label + ' EOF')
            one('callback.eof-')
            require(decoded == shown == int(source['frames']), label + ' short handoff count')
            if mode in ('checksum', 'reference'):
                frames, digest = one('pool.adler32')
                expected = source['adler32']
                policy = 0
                if mode == 'reference':
                    policy, original = one('idct.policy')
                    require(original == 1 and policy in (0, 2), 'Unexpected reference policy')
                if alias == 'widep':
                    same = json.loads(Path(__file__).with_name('idct-match.json').read_text())
                    require(same['fixture_sha256'] == source['sha256'], 'Reference fixture changed')
                    expected = same['simple' if policy == 2 else 'auto']
                require(frames == decoded and (digest & 0xffffffff) == int(expected, 16),
                        label + ' YUV mismatch')
        low = one('ram.lowKiB.peakPictures')[0]
        empty = (values('ram.audio.gaps') or [('', 0)])[0][0]
        require(not no_empty or empty == 0, label + ' audio queue observations')
        print(label, decoded, shown, low, empty, ' '.join(f'{r}/{d}' for r,d in draws), sep=',')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('life', type=Path)
    ap.add_argument('tests', nargs='+')
    ap.add_argument('--mode', choices=('control', 'combined', 'checksum', 'reference', 'guard128'),
                    default='combined')
    ap.add_argument('--no-empty', action='store_true')
    args = ap.parse_args()
    audit(args.life, args.tests, args.mode, args.no_empty)
