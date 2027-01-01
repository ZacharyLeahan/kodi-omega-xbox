# SPDX-License-Identifier: GPL-2.0-or-later
"""Check the original linked MPEG-4 DSP assignments in the exact OXOS baseline."""
import argparse,csv,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from collections import Counter
expected_pe='ffcd5e48fe1c90ae0a07fa6fddb5f8d799c7343c6c7070402d86319ab26bf7ab'
expected_profile='66db09414cd775fc18b817d555aa2a6d8659834acad61d91468ed018315aa42c'
def run(pe,profile):
    if hashlib.sha256(pe.read_bytes()).hexdigest()!=expected_pe:raise ValueError('Use the unstripped Lean control PE')
    if hashlib.sha256(profile.read_bytes()).hexdigest()!=expected_profile:raise ValueError('Use the paired OXOS capture')
    tools=Path(os.environ['LLVM_BIN'])
    pcs=Counter(json.loads(profile.read_text())['cpuSamples']['eips'])
    sym=subprocess.check_output([tools/'llvm-nm.exe','-n',pe],text=True)
    symbols={m[2]:int(m[1],16) for line in sym.splitlines() if (m:=re.fullmatch(r'([0-9a-fA-F]+)\s+\w\s+(\S+)',line))}
    funcs=['_ff_idctdsp_init_x86','_ff_blockdsp_init_x86','_ff_hpeldsp_init','_ff_hpeldsp_init_x86']
    checks=[(0,12,'_ff_simple_idct_mmx'),(0,16,'_ff_simple_idct_put_mmx'),(0,20,'_ff_simple_idct_add_mmx'),
            (1,0,'_ff_clear_block_sse'),(1,4,'_ff_clear_blocks_sse')]
    for delta,width in ((0,16),(16,8)):
        for rounding,prefix in ((0,'put'),(128,'floor')):
            checks.append((2,rounding+delta,f'_put_pixels{width}_8_c'))
            for offset,axis in ((4,'x'),(8,'y'),(12,'xy')):checks.append((3,rounding+delta+offset,f'_xbox_{prefix}{width}_{axis}'))
    names=funcs+list(dict.fromkeys(s[2] for s in checks))
    raw=subprocess.check_output([tools/'llvm-objdump.exe','-d','-Mintel','--no-show-raw-insn','--disassemble-symbols='+','.join(names),pe],text=True)
    counts=Counter()
    assigns={}
    fn=None
    for line in raw.splitlines():
        m=re.fullmatch(r'[\da-f]+ <(\S+)>:',line)
        if m:fn=m[1]; regs={};continue
        m=re.match(r'\s*([\da-f]+):\s+(.+)$',line)
        if not m:continue
        counts[fn]+=pcs[int(m[1],16)]
        if fn not in funcs:continue
        op=m[2].replace('\t',' ')
        value=re.fullmatch(r'mov (e\w+), (0x[\da-f]+)',op)
        if value:regs[value[1]]=int(value[2],16)
        obj='ecx' if fn==funcs[2] else 'eax'
        store=re.fullmatch(r'mov dword ptr \['+obj+r'(?: \+ (0x[\da-f]+))?\], (0x[\da-f]+|e\w+)',op)
        if store:
            x=store[2]
            assigns[fn,int(store[1] or '0',16)]=int(x,16) if x.startswith('0x') else regs.get(x)
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['initializer','slot','installed','address','self_samples'])
    for owner,offset,target in checks:
        if assigns.get((funcs[owner],offset))!=symbols[target]:raise ValueError((funcs[owner],offset,target))
        if owner==2 and (funcs[3],offset) in assigns:raise ValueError('Integer slot overridden')
        w.writerow([funcs[owner],offset,target,f'{symbols[target]:08x}',counts[target]])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('profile',type=Path)
    p.add_argument('pe',type=Path)
    args=p.parse_args()
    run(args.pe,args.profile)
