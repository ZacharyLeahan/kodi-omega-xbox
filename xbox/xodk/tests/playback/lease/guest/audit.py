# SPDX-License-Identifier: GPL-2.0-or-later
"""Audit one 1280x720 24 Hz numbered H.264 chart per screen trace. No device I/O."""
import argparse, hashlib, json, struct
from pathlib import Path


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def marker(path):
    from PIL import Image, ImageStat
    with Image.open(path) as image:
        check(image.size == (640, 480) and image.format == 'JPEG', 'expected SD JPEG')
        y = image.convert('L')
        def bit(x):
            # Chart displayed within 640x360, letterboxed at y=60.
            value = ImageStat.Stat(y.crop((x-3, 95, x+3, 101))).mean[0]
            check(value <= 36 or value >= 220, 'ambiguous bit')
            return int(value >= 220)
        check(bit(45) and not bit(218), 'invalid guard cells')
        return sum(bit(58 + i*13) << i for i in range(13))


def active(path):
    # The guest draws the timer in the top black bar. Compare the movie region separately.
    from PIL import Image
    with Image.open(path) as im:
        return hashlib.sha256(im.convert('RGB').crop((0, 60, 640, 420)).tobytes()).hexdigest()


def summary(path, arm, mode, images=None):
    raw = path.read_bytes()
    a = struct.unpack_from('<64I', raw)
    check(a[0] == 0x464d4f31 and a[45] == 36, 'unrecognized audit layout')
    check(a[2:5] == (1280, 720, 24000), 'unexpected source')
    check(a[43] in (0, 2), 'expected local media')
    check(len(raw) == 256 + a[23]*36, 'truncated trace')
    check(a[23] == a[17] and 3 <= a[55] <= a[23] < 24000, 'invalid draw counts')
    check(not any(a[i] for i in (19,20,24,29,48)), 'overflow, late, lost, swap or pending')
    events = list(struct.iter_unpack('<9I', raw[256:]))
    check(all(x[5] and x[6] for x in events), 'missing serial or latch')
    for i in (0, 5, 6):
        check(all(x[i] < y[i] for x,y in zip(events, events[1:])), 'repeated timestamp or display ID')
    direct, slots, tag, retired = a[55], (a[62] >> 16) & 255, a[62] >> 24, a[62] & 65535
    miss, busy = a[56] & 65535, a[56] >> 16
    check(tag == {'Base': 0xa1, 'Free': 0xa2}[arm], 'wrong arm')
    check(1 <= slots <= 24 and direct + miss + busy == len(events), 'unclassified copies')
    check(retired == 0 if arm == 'Base' else 3 <= retired < direct, 'retirement count')
    row = dict(arm=arm, mode=mode, tag=hex(tag), slots=slots, decoded=a[16],
               recorded=len(events), direct=direct, bank_miss=miss, busy=busy, retired=retired,
               recycled_min=max(0,retired-2), queue_dry=a[18], free_low_KiB=a[14],
               seek_request_ms=a[25], seek_draw_ms=a[27], first_us=events[0][0],
               last_us=events[-1][0], sha256=sha(path))
    if mode == 'eof':
        check(a[22] == 1 and a[25] == 0 and a[16] == len(events) == 480, 'incomplete EOF')
        check([x[0] for x in events] == [round(n*1000000/24) for n in range(480)], 'PTS gap')
    else:
        check(not a[22] and a[25] == a[27] == 9000 and a[26] and a[28], 'wanted paused seek')
        check(sum(x[0]==9000000 for x in events) == 1 and events[-1][0] > 9200000,
              'seek or resume')
        if images:
            ids = [marker(p) for p in images]
            check(ids[1:] == [216,216] and 0 < ids[0] < 216, 'incorrect chart')
            check(active(images[1]) == active(images[2]), 'movie changed on hold')
            check(any(round(x[0]*24/1000000) == ids[0] for x in events), 'missing pause frame')
            row.update(paused_marker=ids[0], seek_marker=ids[1], held_marker=ids[2],
                       paused_jpeg_sha256=sha(images[0]), seek_jpeg_sha256=sha(images[1]),
                       held_jpeg_sha256=sha(images[2]), active_rgb_sha256=active(images[1]))
    return row


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arm',choices=['Base','Free'])
    p.add_argument('mode',choices=['stop','eof'])
    p.add_argument('trace',type=Path)
    p.add_argument('--images',nargs=3,type=Path,metavar=('PAUSE','SEEK','HOLD'))
    args = p.parse_args()
    print(json.dumps(summary(args.trace,args.arm,args.mode,args.images)))
