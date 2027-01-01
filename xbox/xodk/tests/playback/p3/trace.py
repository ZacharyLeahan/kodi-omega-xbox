# SPDX-License-Identifier: GPL-2.0-or-later
"""Decode the optional post-playback h264.bin from the physical PIII test."""
import argparse
import csv
from pathlib import Path
import struct
import sys


def records(data):
    header = struct.Struct('<4I')
    marker = struct.Struct('<4i4I')
    if len(data) < header.size:
        raise ValueError('Missing trace header')
    count, drawn, _, _ = header.unpack_from(data)
    if max(count, drawn) > 3600 or len(data) != header.size + (count + drawn)*marker.size:
        raise ValueError('Partial or mismatched trace')
    for i, row in enumerate(marker.iter_unpack(data[header.size:])):
        pts, size, out_pts, kind, start_ms, end_ms, cycles, queue = row
        yield ('packet' if i < count else 'draw', i if i < count else i-count,
               pts, size, out_pts, kind, start_ms, end_ms, cycles, queue,
               round(cycles / 733333.333, 4))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['phase', 'index', 'pts', 'bytes_or_pitch', 'output_pts',
                     'output_picture_type', 'start_ms', 'end_ms', 'cycles',
                     'queue_or_cumulative_frames', 'elapsed_ms'])
    writer.writerows(records(args.input.read_bytes()))
