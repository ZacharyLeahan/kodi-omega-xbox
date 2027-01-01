#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate only synthetic charts in an explicit scratch directory."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess

chart = "crop=1280:720:'if(lt(t,8),80,80+80*sin(4*t))':'if(lt(t,8),44,44+44*sin(7*t))'"
encoder = {
    'avc': 'libx264 -profile:v baseline -tune fastdecode -preset veryfast -crf 21 -refs 1 -bf 0',
    'high': 'libx264 -profile:v high -preset veryfast -crf 21 -refs 2 -bf 2',
    'part2': 'mpeg4 -q:v 4 -bf 0',
}


def generate(ff, output, row):
    name = row['alias']
    width, height, duration = (int(row[k]) for k in ('width', 'height', 'seconds'))
    fps = int(row['frames']) // duration
    target = output / row['name']
    filters = chart
    if height < 600 and name != 's480':
        filters += f",crop=1280:{int(1280 * height / width) // 2 * 2}:0:(ih-oh)/2"
    filters += ",drawbox=x=72:y=60:w=384:h=32:color=black:t=fill"
    filters += ",drawbox=x=80:y=64:w=20:h=24:color=white:t=fill"
    for bit in range(13):
        filters += f",drawbox=x={106 + 26*bit}:y=64:w=20:h=24:color=white:t=fill:enable='bitand(n,{1<<bit})'"
    if height != 720:
        filters += f",scale={width}:{height}:flags=bilinear,setsar=1"
    flags = encoder[row['codec']]
    if name == 'high':
        flags = 'libx264 -preset veryfast -crf 22'
    elif name == 'part2':
        flags = 'mpeg4 -bf 0 -q:v 5'
    if not target.exists():
        subprocess.run([ff, '-v', 'error', '-nostdin', '-n', '-filter_threads', '1',
                        '-f', 'lavfi', '-i', f'testsrc2=size=1440x810:rate={fps}',
                        '-f', 'lavfi', '-i', 'sine=frequency=330:sample_rate=48000',
                        '-t', str(duration), '-vf', filters, '-g', str(fps),
                        '-threads', '4' if height == 720 else '1', '-c:v', *flags.split(),
                        '-movflags', '+faststart', '-ac', '2', '-c:a', 'aac', '-b:a', '128k', target],
                       check=True)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    visible = subprocess.check_output(
        [ff, '-v', 'error', '-nostdin', '-threads', '1', '-i', target, '-map', '0:v:0',
         '-filter_threads', '1', '-threads', '1', '-c:v', 'rawvideo', '-pix_fmt', 'yuv420p',
         '-fps_mode', 'passthrough', '-f', 'hash', '-hash', 'adler32', '-'], text=True).strip().split('=')[-1]
    print(name, digest, visible, 'match' if digest == row['sha256'] and visible == row['adler32']
          else 'fixture differs, compare only against this new file', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('aliases', nargs='+')
    args = parser.parse_args()
    with Path(__file__).with_suffix('.csv').open(newline='') as f:
        fixtures = {r['alias']: r for r in csv.DictReader(f)}
    if not set(args.aliases) <= set(fixtures):
        parser.error('Use one or more of ' + ', '.join(fixtures))
    args.out.mkdir(exist_ok=True, parents=True)
    for key in args.aliases:
        generate(os.environ.get('FFMPEG', 'ffmpeg'), args.out, fixtures[key])


if __name__ == '__main__':
    main()
