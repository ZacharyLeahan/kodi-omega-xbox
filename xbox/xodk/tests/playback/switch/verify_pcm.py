# SPDX-License-Identifier: GPL-2.0-or-later
"Verify logged decoder positions and PCM windows against host-decoded audio."
import argparse
from datetime import datetime
from pathlib import Path
import re
import struct
import subprocess


def compare(pcm, text, repeats):
    starts = re.findall(r'(\d+-\d+-\d+ [0-9:.]+).*QA seek begin target=(\d+) from=(\d+)', text)
    ends = re.findall(r'(\d+-\d+-\d+ [0-9:.]+).*QA seek ready target=(\d+) cursor=(\d+) '
                      r'count=(\d+) checksum=(\d+)', text)
    targets = [396900, 198450, 714420] * repeats
    if repeats < 1 or len(starts) != len(targets) or len(ends) != len(targets):
        raise ValueError('Missing, duplicate or unexpected seek evidence')
    for (begin, key, old), (end, sample, cursor, size, checksum), expected in zip(starts, ends, targets):
        if key != sample or cursor != sample or int(sample) != expected or not 1 <= int(size) <= 256:
            raise ValueError('Unexpected seek target or frame count')
        window = pcm[4 * expected:4 * (expected + int(size))]
        if len(window) != 4 * int(size):
            raise ValueError('Incomplete reference samples')
        value = 2166136261
        for (word,) in struct.iter_unpack('<H', window):
            value = ((value ^ word) * 16777619) & 0xffffffff
        if value != int(checksum):
            raise ValueError(f'PCM mismatch at {expected}')
        elapsed = datetime.fromisoformat(end) - datetime.fromisoformat(begin)
        yield int(old), expected, int(size), value, round(elapsed.total_seconds() * 1000)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('track', type=Path)
    parser.add_argument('log', type=Path)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    data = subprocess.check_output([args.ffmpeg, '-nostdin', '-loglevel', 'error', '-i',
                                    str(args.track), '-map', '0:a:0', '-f', 's16le', '-'])
    if len(data) != 793800 * 4:
        raise ValueError('Expected the 18 s stereo 44.1 kHz fixture')
    results = list(compare(data, args.log.read_text(errors='replace'), args.repeats))
    print('before,target,frames,checksum,guest_ms')
    for row in results:
        print(*row, sep=',')
