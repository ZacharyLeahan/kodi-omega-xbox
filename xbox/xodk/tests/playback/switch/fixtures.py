# SPDX-License-Identifier: GPL-2.0-or-later
"Generate compact, tagged stereo signals for the media-switch test."
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def generate(out, ffmpeg):
    out.mkdir(parents=True, exist_ok=False)
    cmd = [ffmpeg, '-nostdin', '-v', 'error', '-n']
    cover = out / 'embedded.png'
    subprocess.run(cmd + ['-f', 'lavfi', '-i', 'testsrc=size=256x256',
                          '-frames:v', '1', str(cover)], check=True)
    art = cover.read_bytes()
    manifest = {}
    for ext, codec in [('flac', ['-c:a', 'flac', '-sample_fmt', 's16']),
                       ('mp3', ['-c:a', 'libmp3lame', '-b:a', '128k'])]:
        for number, freq in enumerate((430, 730), 1):
            path = out / f'switch{number}.{ext}'
            signal = f'sine=frequency={freq}:duration=18:sample_rate=44100'
            subprocess.run(cmd + [
                '-f', 'lavfi', '-i', signal, '-i', str(cover),
                '-map', '0:a', '-map', '1:v', '-ac', '2', *codec,
                '-c:v', 'copy', '-disposition:v', 'attached_pic',
                '-metadata:s:v', 'comment=Cover (front)',
                '-metadata', f'album=Switch {ext.upper()}',
                '-metadata', 'artist=Omega QA', '-metadata', f'track={number}/2',
                '-metadata', f'title=Signal {number}', str(path)], check=True)
            pcm = subprocess.check_output(cmd + ['-i', str(path), '-map', '0:a',
                                                 '-f', 's16le', '-'])
            data = path.read_bytes()
            if len(pcm) != 793800 * 4 or art not in data:
                raise ValueError(f'{path.name}: wrong PCM length or missing art')
            manifest[path.name] = dict(sha256=hashlib.sha256(data).hexdigest(),
                                       pcm_sha256=hashlib.sha256(pcm).hexdigest(),
                                       frames=len(pcm) // 4, hz=freq)
    (out / 'audio.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    generate(args.out, args.ffmpeg)
