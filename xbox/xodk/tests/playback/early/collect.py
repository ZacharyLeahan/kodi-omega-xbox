# SPDX-License-Identifier: GPL-2.0-or-later
"""Convert the tail of a completed offline diagnostic run into a sanitized pair."""
import argparse
import json
from pathlib import Path
import re
from score import SOURCES, read


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', choices=SOURCES)
    parser.add_argument('order')
    parser.add_argument('summary', type=Path, help='yt-res.log from the isolated test')
    parser.add_argument('markers', type=Path, help='Matching h264.bin')
    parser.add_argument('--checked', action='store_true', help='Pixel signature pass')
    parser.add_argument('--out', type=Path, required=True, help='New run file with .json suffix')
    args = parser.parse_args()
    if not re.fullmatch('[0-5]{1,16}', args.order):
        parser.error('Pass order must use selectors 0 to 5')
    if args.out.suffix != '.json' or args.out.exists() or args.out.with_suffix('.bin').exists():
        parser.error('Use a new pair of output files')
    lines = args.summary.read_text().splitlines()[-len(args.order):]
    keys = set('wall decoded packets bytes ticks idle free done mask selected sig refs fallback mode'.split())
    keys |= {f'h{i}' for i in range(8)}
    rows = []
    for line in lines:
        row = {k:int(v) for k, v in re.findall(r'(\w+)=(\d+)', line) if k in keys}
        if set(row) != keys or not line.startswith('1280x720 '):
            parser.error('Missing diagnostic data')
        rows.append(row)
    item = dict(source=args.source, order=args.order, checked=int(args.checked), rows=rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.with_suffix('.bin').open('xb') as f:
        f.write(args.markers.read_bytes())
    with args.out.open('x') as f:
        json.dump(item, f, indent=2)
    data = read(args.out, False)
    print('Checked', len(data), 'passes for input', data[0][0]['stream_sha256'])


if __name__ == '__main__':
    main()
