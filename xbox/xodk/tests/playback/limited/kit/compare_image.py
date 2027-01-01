"""Reproduce one Omega homebrew preload experiment on a pinned pair of laboratory inputs."""
import csv
import hashlib
from pathlib import Path
import struct
import sys

INPUTS = {
    '8995a7b159fef5b168c661950078e56561150aa69560a141ad9f04bcb66669c0':
        'a587249e1af5621e3195d071b8ca244dfc6b85cb4cc6f479f1e07e0ea7cfbf41',
    'ad4e9f65506455b5c948213df6be3d3782bdfae695b1e24935a158106ed464c9':
        '13473bc399b74b39375da6b9e022ce8de066df59e2e6c5dee8c1a33467542735',
    'ee6d30d18173d4c3ca37ec500d66e56adfbc7c5cd6360136189623691cddc28d':
        '6afb502979e17dc36598bb08d3ad7893ed818ab12c0b5153f3c544f0d10522b3',
    'b5b8156a559363f0ba8cf50dd1f28f362b9324af1e43186cb135a88837675a8f':
        'c972f79dc821fc2f26d1cd7c33589223aff07b78bf270142a47d2e2039d5f82f',
}
PAGE = 4096

def digest(data):
    return hashlib.sha256(data).hexdigest()

def check(ok):
    if not ok:
        raise ValueError('Unexpected test input or layout')

def main(xbe, pe, out, table):
    x = Path(xbe).read_bytes()
    p = Path(pe).read_bytes()
    check(INPUTS.get(digest(x)) == digest(p))
    check(x[:4] == b'XBEH')
    y = bytearray(x)
    base, hdr, image = struct.unpack_from('<III', x, 0x104)
    n, desc = struct.unpack_from('<II', x, 0x11c)
    pos = struct.unpack_from('<I', p, 0x3c)[0]
    check(p[pos:pos+4] == b'PE\0\0' and n == struct.unpack_from('<H', p, pos+6)[0])
    first = pos + 24 + struct.unpack_from('<H', p, pos+20)[0]
    rows, fields = [], []
    for i in range(n):
        at = desc - base + 56*i
        flags, va, size, start, raw, label = struct.unpack_from('<6I', x, at)
        nm, vs, rva, rs, offset = struct.unpack_from('<8sIIII', p, first+40*i)
        name = nm.rstrip(b'\0').decode('ascii')
        check(nm.rstrip(b'\0') == x[label-base:label-base+8].split(b'\0')[0])
        check(va == base+rva and flags & 2 and p[offset:offset+raw] == x[start:start+raw])
        keep = size
        if name in ('.eh_fram', '.gcc_exc'):
            check(flags == 2 and i+1 < n and va % PAGE == 0 and size % PAGE == 0)
            check(struct.unpack_from('<I', x, at+56+4)[0] == va+size)
            check(0 < raw <= vs <= rs <= size)
            if name == '.eh_fram':
                check(p[offset+vs-4:offset+vs] == bytes(4) and raw+4 == vs)
            keep = (max(vs, rs, raw) + PAGE-1) // PAGE * PAGE
            check(keep < size)
            struct.pack_into('<I', y, at+8, keep)
            fields.append(at+8)
        rows.append(dict(section=name,flags=flags,virtual_address=va,pe_virtual=vs,pe_raw=rs,
                         xbe_raw=raw,xbe_virtual=size,variant_virtual=keep,removed_pages=(size-keep)//PAGE))
    check(len(fields) == 2 and sum(r['removed_pages'] for r in rows) == 364)
    undo = y[:]
    for at in fields:
        undo[at:at+4] = x[at:at+4]
    check(undo == x)
    print('size of image', image, 'bytes, file', len(x), 'bytes, offset of changed fields', fields)
    print('original', digest(x), 'test variant', digest(y))
    with Path(out).open('xb') as f:
        f.write(y)
    with Path(table).open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

if __name__ == '__main__':
    main(*sys.argv[1:])
