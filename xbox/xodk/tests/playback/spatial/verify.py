# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline checks for the archived host comparisons and score validation."""
import csv
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from score import read, compare

HERE = Path(__file__).resolve().parent


def archive():
    with (HERE / 'results.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    cases = {(r['source'], int(r['fast'])):r for r in rows}
    assert len(rows) == len(cases) == 12
    for name in ('bunny24', 'h2420', 'b2420', 'slices', 'temporal', 'plain'):
        normal, fast = cases[name, 0], cases[name, 1]
        for key in normal:
            if key not in ('fast', 'yuv_sha256'):
                assert normal[key] == fast[key], (name, key)
        for row in (normal, fast):
            assert row['shadow'] == row['pair'] == row['bank_mode'] == '1'
            for key in ('file_sha256', 'yuv_sha256', 'motion_sha256'):
                assert len(bytes.fromhex(row[key])) == 32
            assert int(row['skips']) >= int(row['b_skips']) >= int(row['interior'])
            assert int(row['interior']) >= int(row['both']) >= int(row['ref0']) >= int(row['hits'])
            assert int(row['median']) <= int(row['ref0'])
            assert int(row['colzero']) <= int(row['nonzero'])
            assert int(row['zero']) <= int(row['hits']) <= int(row['zero']) + int(row['nonzero'])
            if name == 'b2420':
                assert row['motion_bytes'] == row['hits'] == '0'
                assert row['motion_sha256'] == hashlib.sha256(b'').hexdigest()
            else:
                assert int(row['motion_bytes']) > 0 and int(row['hits']) > 0
    for key, expected in [('frames', 3480), ('motion_bytes', 951282168),
                          ('b_skips', 4672248), ('hits', 3225136)]:
        assert sum(int(r[key]) for r in rows) == expected
    with (HERE / 'code.csv').open(encoding='utf-8-sig', newline='') as f:
        code = {r['name']:r for r in csv.DictReader(f)}
    assert len(code) == 4
    assert int(code['testcabac']['size']) - int(code['basecabac']['size']) == 1200
    for row in code.values():
        for key in ('text_sha256', 'input_object_sha256'):
            assert len(bytes.fromhex(row[key])) == 32


def synthetic():
    # Entirely fabricated timestamps only to exercise parser failure modes.
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / 'fixture.json'
        data = bytearray(struct.pack('<4I', 12, 0, 0, 0))
        rows = []
        for i in range(4):
            hash_words = {f'h{k}':k + 1 for k in range(8)}
            rows.append(dict(mask=i, selected=i, wall=30, decoded=2, packets=2,
                             bytes=5, ticks=30, idle=0, free=5000, done=1,
                             sig=0x31415926, refs=2, fallback=0, mode=48, **hash_words))
            for n, record in enumerate([(1, 2, -1, 0), (2, 3, 1, 1), (-1, 0, 2, 3)]):
                data += struct.pack('<4i4I', *record, n * 10, n * 10 + 10, 7333333, n)
        p.with_suffix('.bin').write_bytes(data)
        meta = dict(source='Y72024fast', order='0123', checked=0, rows=rows)
        p.write_text(json.dumps(meta))
        phases = list(compare(read(p, False)))
        assert len(phases) == 12 and all(r['throughput_gain_pct'] == 0 for r in phases)
        for key in ('h3', 'sig', 'decoded', 'fallback', 'refs', 'mode', 'selected'):
            rows[2][key] += 1
            p.write_text(json.dumps(meta))
            try:
                read(p, False)
            except ValueError:
                pass
            else:
                raise AssertionError('Accepted wrong ' + key)
            rows[2][key] -= 1


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required')
    archive()
    synthetic()
    print('Host archive and offline score checks passed.')
