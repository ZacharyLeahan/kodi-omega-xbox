# SPDX-License-Identifier: GPL-2.0-or-later
"""Audit isolated XODK life.log segments, without retaining kernel or object addresses."""
from collections import Counter
from pathlib import Path
import csv
import sys

def check(lines):
    records = []
    for line in lines:
        t, thread, owner, tag, a, b = line.split()
        records.append((int(t), tag, int(a), int(b), thread, owner))
    starts = [i for i, r in enumerate(records) if r[1] == 'open+']
    starts.append(len(records))
    for start, end in zip(starts, starts[1:]):
        run = records[start:end]
        yield measure(run)

def measure(run):
    def matching(tag):
        return [row for row in run if row[1] == tag]
    def first(tag):
        found = matching(tag)
        if len(found) != 1:
            raise ValueError(f'expected one {tag}, got {len(found)}')
        return found[0]

    counts = Counter()
    for t, name, a, b, thread, owner in run:
        if name[-1:] in ('+', '-'):
            key = (name[:-1],thread,owner)
            counts[key] += 1 if name[-1]=='+' else -1
            if counts[key] < 0:
                raise ValueError(f'unpaired {name}')
    if any(counts.values()):
        raise ValueError('unbalanced lifecycle markers')
    work = first('run.return')
    if work[2] != 1 or first('gpu.upload-')[2] != 1:
        raise ValueError('decode or GPU upload failed')
    close = next(row for row in matching('close+') if row[0] >= first('worker+')[0])
    finish = next(row for row in matching('close-') if row[0] >= first('movie.destroy-')[0])
    join = next(row for row in matching('join+') if row[0] >= close[0])
    joined = next(row for row in matching('join-') if row[0] >= join[0])
    eof = not work[3]
    if bool(matching('callback.eof-')) != eof or first('worker-')[0] > joined[0]:
        raise ValueError('unexpected callback or worker lifetime')
    held = first('frames')
    if eof and any(held[2:4]):
        raise ValueError('EOF with queued frames')
    for row in matching('ring.retire-'):
        if not row[3] or any(set_[2] for set_ in matching('ring.retained')):
            raise ValueError('unconfirmed borrowed GPU surfaces')
    def duration(name):
        return first(name+'-')[0]-first(name+'+')[0] if matching(name+'+') else ''
    def item(name, index):
        return first(name)[index] if matching(name) else ''
    bookmark = first('bookmark+')[0], first('bookmark-')[0]
    allocs = [e for e in matching('http.factory') if bookmark[0]<=e[0]<=bookmark[1]]
    for event in allocs:
        if event[2]!=104 or not any(d[5]==event[5] and event[0]<=d[0]<=bookmark[1]
                                    for d in matching('http.destroy-')):
            raise ValueError('HTTP probe did not close inside bookmark')
    return dict(width=first('gpu.upload+')[2],height=first('gpu.upload+')[3],
                direct_first=first('gpu.upload-')[3],open_to_draw_ms=first('gpu.upload-')[0]-run[0][0],
                seek_ms=item('seek.draw',2), landed_ms=item('seek.draw',3),
                seek_wait_ms=(first('seek.draw')[0]-first('seek+')[0]) if matching('seek.draw') else '',
                eof=int(eof),join_ms=joined[0]-join[0],bookmark_ms=duration('bookmark'),
                http_allocations=len(allocs),audio_ms=duration('destroy.audio'),
                gpu_wait_ms=duration('gpu.fence'),retired=item('ring.retire+',2),
                release_ms=duration('gpu.release'),movie_ms=duration('movie.destroy'),
                stream_ms=duration('network.release'),lan_joins=len(matching('lan.join+')),
                close_ms=finish[0]-close[0])

if __name__ == '__main__':
    rows = list(check(Path(sys.argv[1]).read_text().splitlines()))
    if not rows:
        raise SystemExit('no playback attempts')
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
