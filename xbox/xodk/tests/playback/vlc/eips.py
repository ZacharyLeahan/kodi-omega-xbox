# SPDX-License-Identifier: GPL-2.0-or-later
"""Associate OXOS instruction samples with an exact unstripped linked decoder."""
import argparse,collections,csv,hashlib,json,os,re,subprocess,sys
from pathlib import Path

def get_eips(profile,exe,symbol):
    data=json.loads(profile.read_text())
    if data.get('format')!='xodk-profile' or data.get('version')!=1:
        raise ValueError('Expected xodk-profile version 1')
    samples=data['cpuSamples']['eips']
    counts=collections.Counter(samples)
    tool=Path(os.environ['LLVM_BIN'])/'llvm-objdump.exe'
    raw=subprocess.check_output([tool,'-d','-Mintel','--no-show-raw-insn','--disassemble-symbols='+symbol,exe],text=True)
    instr={int(g[1],16):g[2].split(' <')[0].replace('\t',' ') for line in raw.splitlines()
           if (g:=re.match(r'\s*(\w+):\s+(.+)$',line))}
    if not instr:raise ValueError('Missing symbol')
    hits=sum(counts[k] for k in instr)
    print('SHA256',hashlib.sha256(exe.read_bytes()).hexdigest(),hashlib.sha256(profile.read_bytes()).hexdigest(),file=sys.stderr)
    print(symbol,hits,len(samples),round(100*hits/len(samples),2),file=sys.stderr)
    for k in sorted(instr,key=lambda k:-counts[k]):
        if counts[k]:
            yield [f'{k:08x}',counts[k],instr[k]]

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('profile',type=Path)
    p.add_argument('exe',type=Path)
    p.add_argument('--symbol',default='_mpeg4_decode_block')
    args=p.parse_args()
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['pc','samples','instruction'])
    writer.writerows(get_eips(args.profile,args.exe,args.symbol))
