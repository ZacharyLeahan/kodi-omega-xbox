# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline optimistic selection across verified, equal-payload Fast trials.

Do not report these synthetic rows as actual throughput. Switching a decoder
for free after seeing a packet's timings is intentionally infeasible.
"""
import argparse
import csv
from pathlib import Path
from statistics import mean
from headroom import describe, read
from ramcheck import check, lines, require

def gather(cohorts, rate):
    src = f'Y720{rate}fast'
    modes = {}
    keys = set()
    for label, path in cohorts.items():
        runs = [r for r in lines(path/'passes.csv')
                if r['source'] == src and r['checked'] == '0']
        keys.update((r['stream_sha256'], r['pts_size_sha256'], r['loop_filter'],
                     r['packets'], r['source']) for r in runs)
        require(len(keys) == 1, 'different payload, PTS or settings')
        name = runs[0]['receipt']
        work = read(path/(name+'-packets.csv'))
        for i, r in enumerate(runs[:len(runs)//2]):
            j = len(runs)-1-i
            require(r['variant'] == runs[j]['variant'], 'wrong order')
            k = label+'/'+r['variant']
            require(k not in modes, 'duplicate mode')
            modes[k] = (work['m'+str(i)], work['m'+str(j)])
    return keys.pop()[0], modes

def cases(modes):
    avg = {k:list(map(mean, zip(*arms))) for k, arms in modes.items()}
    n = len(next(iter(avg.values())))
    require(all(len(row)==n for row in avg.values()), 'packet counts')
    best = min(avg, key=lambda k:sum(avg[k]))
    yield 'lowest_mean', best, avg[best]
    for arms in (avg, {k+str(i):row for k, pair in modes.items() for i,row in enumerate(pair)}):
        label = 'best_of_means' if arms is avg else 'best_of_repeats'
        yield label, 'synthetic', list(map(min,zip(*arms.values())))

def measure(cohorts):
    for path in cohorts.values():
        check(path)
    for rate in (24,25):
        digest, modes = gather(cohorts, rate)
        for kind, variant, work in cases(modes):
            for extra in (0,2,4):
                row = describe(work,rate,extra)
                a,b = row['q10_start'],row['q10_end_exclusive']
                # Equivalent nominal P6 clocks, not processor counters.
                period = 1000/rate
                deficit = max(0, sum(work[a:b]) + (b-a)*extra - period*(b-a+10))
                cost = round(733000*deficit/((b-a)*3600), 2) if b>a else 0
                yield dict(method=kind, variant=variant, modes=len(modes),
                           stream_sha256=digest, **row,
                           q10_clocks_per_macroblock_to_save=cost)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tests', type=Path, default=Path(__file__).resolve().parent.parent)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    results = list(measure({name:args.tests/name/'physical'
                            for name in ('early','uv','spatial')}))
    with args.out.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(results)
    for r in results:
        if r['assumed_extra_ms'] == 0:
            print(r['fps'], r['method'], r['variant'], r['avg_decoder_fps'],
                  r['peak_ms'], r['gain_pct_q10'], r['q10_clocks_per_macroblock_to_save'])

if __name__ == '__main__':
    main()
