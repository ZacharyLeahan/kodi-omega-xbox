# SPDX-License-Identifier: GPL-2.0-or-later
"""Discrete, matched busy-time bounds for adding an HTTP ring. Offline only."""
import argparse
import csv
from pathlib import Path
from typing import NamedTuple

MIB = 1048576
BASE = 2
COST = 46.0  # CPU ms per MiB shifted to a different interval, scenario only
RATE = 8.0   # MiB per second of usable application transfer, scenario only


class Slot(NamedTuple):
    start: float
    end: float
    size: int
    target: int
    local: int
    network: int

    @property
    def mib(self):
        return self.size / MIB

    @property
    def gap(self):
        return self.network - self.target


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        fields = list(dict.fromkeys(k for r in rows for k in r))
        output = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        output.writeheader()
        for row in rows:
            output.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})


def strongest(values):
    """Maximum sum over all contiguous intervals, including the empty one."""
    start = 0
    amount = 0.
    best = (0., 0, 0)
    for end, delta in enumerate(values, 1):
        amount += delta
        if amount <= 1e-9:
            amount, start = 0., end
        elif amount > best[0] + 1e-9:
            best = amount, start, end
    return best


def solve(rows, cost=COST, rate=RATE, save=0., efficiency=0.):
    # If z = change in extra inventory, transfer is size+z. The CPU condition
    # is network - save*local - efficiency*cost*size + (1-efficiency)*cost*z
    # <= target. Wire and CPU bounds both apply.
    unit = cost * (1 - efficiency)
    room = [min(rate*s.target/1000 - s.mib,
                (save*s.local + efficiency*cost*s.mib - s.gap)/unit) for s in rows]
    required = [0.] * (len(rows) + 1)
    for i in reversed(range(len(rows))):
        required[i] = max(0., required[i+1] - room[i])
    invalid = sum(y < -s.mib-1e-8 for y, s in zip(room, rows))
    required_peak, start, end = strongest(-value for value in room)
    assert abs(required_peak-max(required)) < 1e-6
    earliest = start
    while earliest > 0 and required[earliest] > 1e-8:
        earliest -= 1
    return required, start, end, earliest, invalid


def bounds(rows, cost=COST, rate=RATE):
    q, i, j, fill, invalid = solve(rows, cost, rate)
    fixed = strongest(s.gap-cost*s.mib for s in rows)[0]
    total = strongest(s.gap for s in rows)[0]
    return dict(cost_ms_MiB=cost, rate_MiB_s=rate,
                largest_busy_excess_ms=total, fixed_excess_ms=fixed,
                extra_MiB=max(q), start_s=rows[i].start if j else None,
                end_s=rows[j-1].end if j else None,
                latest_begin_fill_s=rows[fill].start if j and not invalid else None,
                invalid_bins=invalid, initial_MiB=q[0],
                possible_if_enough_space=not invalid and q[0]<1e-8)


def threshold(rows, extra, optimize):
    """Smallest uniform gain permitting a schedule with zero modeled carry."""
    def ok(value):
        q, *_, bad = solve(rows, **{optimize: value})
        return not bad and q[0] < 1e-8 and max(q) <= extra+1e-8
    if ok(0.):
        return 0.
    lo, hi = 0., .99999
    if not ok(hi):
        return None
    for _ in range(24):
        center = (lo+hi)/2
        if ok(center):
            hi = center
        else:
            lo = center
    return 100*hi


def replay(rows, cap, rate, begin, end):
    # Keep cap extra bytes filled at entry. In this one interval only,
    # refill at a constant ceiling. Do not pay for unused transfer.
    used = 0.
    work = []
    for s in rows[begin:end]:
        received = min(rate*s.target/1000, s.mib+used)
        used += s.mib-received
        work.append(s.gap+COST*(received-s.mib))
        if used > cap+1e-8:
            return dict(rate_MiB_s=rate, exceeds_extra_at_end_s=s.end)
    return dict(rate_MiB_s=rate, used_end_MiB=used, transient_excess_ms=strongest(work)[0])


def outage(rows, cost, rate, length):
    """Worst position for a single zero-arrival interval after four seconds.

    Compute minimum headroom before/after the fault in linear time. Forward
    inventory from empty checks whether a startup preload would also be needed.
    """
    need, *_, invalid = solve(rows, cost, rate)
    if invalid or need[0] > 1e-8:
        raise ValueError('Baseline already fails the zero-carry model')
    change = [min(rate*s.target/1000-s.mib, -s.gap/cost) for s in rows]
    before = [0.]
    for z in change:
        before.append(max(0., before[-1]-z))
    at_fault = [(i,sum(s.mib for s in rows[i:i+length])+need[i+length])
                for i in range(4,len(rows)-length)]
    fault, reserve = max(at_fault,key=lambda p: before[p[0]] + p[1])
    cap = max(max(need),before[fault]+reserve)
    have = [0.]
    for z in change:
        have.append(min(cap,have[-1]+z))
    return dict(cost_ms_MiB=cost,rate_MiB_s=rate,blackout_bins=length,
                first_s=rows[fault].start,extra_MiB=cap,
                reachable_from_empty=all(have[i]+1e-8>=q for i,q in at_fault))


def results(directory, out):
    out.mkdir(parents=True, exist_ok=False)
    slots = {}
    for r in read(directory/'slots.csv'):
        slots.setdefault(r['film'], []).append(Slot(float(r['start']),float(r['end']),
            *[int(r[k]) for k in ('size','target','local','network')]))
    fit, tiers, profile = [], [], []
    for film, rows in slots.items():
        assert all(s.start==i and s.local<=s.target and min(s.target,s.size)>0 for i,s in enumerate(rows))
        for cost in (40.,46.,55.):
            for rate in (4.,6.,8.,11.25):
                fit.append(dict(film=film, **bounds(rows,cost,rate)))
        for mb in (2,12,20):
            extra=mb-BASE
            target=strongest(s.gap for s in rows)[0]
            fixed=strongest(s.gap-COST*s.mib for s in rows)[0]
            tiers.append(dict(film=film, ring_MiB=mb, extra_MiB=extra,
                              cpu_floor_ms=max(0.,fixed,target-COST*extra),
                              local_equivalent_pct=threshold(rows,extra,'save'),
                              network_efficiency_pct=threshold(rows,extra,'efficiency')))
        if film=='S3':
            required, *_=solve(rows)
            for i in range(820,875):
                s=rows[i]
                recv=s.mib+required[i+1]-required[i]
                assert -1e-8 <= recv <= RATE*s.target/1000+1e-8
                profile.append(dict(start_s=i, demand_MiB=s.mib, target_ms=s.target,
                                    net_busy_ms=s.network, gap_ms=s.gap,
                                    start_extra_MiB=required[i], planned_receive_MiB=recv))
    write(out/'bounds.csv',fit)
    write(out/'tiers.csv',tiers)
    write(out/'sintel.csv',profile)
    write(out/'outage.csv',[dict(film=film,**outage(slots[film],cost,RATE,n))
                            for film in ('S3','T3') for cost in (40.,46.,55.) for n in (1,2)])
    write(out/'flat.csv',[dict(start_s=t, end_s=871, extra_MiB=18,
                            **replay(slots['S3'],18,r,t,871))
                            for t in (828,838) for r in (3.3,3.4,3.5,3.6)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--input', type=Path, default=Path(__file__).resolve().parent)
    options = parser.parse_args()
    results(options.input, options.out)
