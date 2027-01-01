"""Map selected FFmpeg arrays in the pinned diagnostic. Sizes are declaration payload, excluding alignment."""
from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

def main(nm, program, destination):
    exe = Path(program).read_bytes()
    if sha256(exe).hexdigest() != '9ddb21d98ca4a6e91406936b3e65bad7c5aa00d5d172343a124eef2fa1fc51e7':
        raise ValueError('Requires laboratory guardProofSD.exe with symbols')
    lines = subprocess.check_output([nm, '-n', '-C', program]).decode('utf-8', 'replace').splitlines()
    symbols = {line[11:]:int(line[:8],16) for line in lines if len(line)>11 and line[9] in 'dD'}
    totals = Counter()
    entries = []
    def entry(group, name, count, size):
        start = symbols[name]
        end = start+count*size
        if not 20557824+19380 <= start < end <= 20557824+2824908:
            raise ValueError('Outside zero-filled XBE data')
        if any(start < a < end for a in symbols.values()):
            raise ValueError('Other symbol inside array')
        entries.append(dict(group=group,symbol=name,address=start,elements=count,element_bytes=size,payload_bytes=count*size))
        totals[group] += count*size
    for ty, width in (('float',4),('int32',4),('double',8)):
        for exponent in range(3,18):
            n = 1 << exponent
            entry('transform',f'_ff_tx_tab_{n}_{ty}',n//4+1,width)
    for name,n in (('xyzgamma',4096),('rgbgammainv',4096),('rgbgamma',65536),('xyzgammainv',65536)):
        entry('XYZ gamma',f'_{name}_tab',n,2)
    for suffix,width in (('exp',1),('value',4)):
        entry('MPEG audio',f'_ff_table_4_3_{suffix}',(8191+16)*4,width)
    entry('MPEG-4 RL','_mpeg4_init_static.rl_vlc_table.173',32*1072,4)
    entry('MS MPEG-4 VLC','_msmpeg4_decode_init_static.vlc_buf',3714+2694+1636+2648+1532+2488,4)
    for suffix,n in ((29,940),(30,962)):
        entry('MS MPEG-4 VLC',f'_msmpeg4_decode_init_static.rl_vlc_table.{suffix}',32*n,4)
    entry('IntraX8','_x8_vlc_init.vlc_buf',28150,4)
    print(dict(totals),sum(totals.values()))
    with Path(destination).open('x',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=entries[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(sorted(entries,key=lambda entry:entry['address']))

if __name__ == '__main__':
    main(*sys.argv[1:])
