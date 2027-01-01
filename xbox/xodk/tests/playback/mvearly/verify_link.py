# SPDX-License-Identifier: LGPL-2.1-or-later
"""Check a pre-strip PE against the exact COFF text of the selected playback objects."""
from pathlib import Path
import argparse,hashlib,struct
def sha(blob):return hashlib.sha256(blob).hexdigest()
def one(values,what):
    if len(values)!=1:raise ValueError(f'{what} needs exactly one match, found {len(values)}')
    return values[0]
class Coff:
    def __init__(self,path,pe):
        data=self.data=path.read_bytes()
        if pe:
            off,=struct.unpack_from('<I',data,60)
            if data[:2]!=b'MZ' or data[off:off+4]!=b'PE\0\0':raise ValueError('Expected unstripped DOS/PE')
            off+=4
        else:off=0
        machine,ns,_,sp,nn,op,_=struct.unpack_from('<HHIIIHH',data,off)
        if machine!=0x14c or not sp or not nn:raise ValueError('Require x86 COFF symbols. Use the PE before stripping.')
        st=sp+18*nn
        if st+4>len(data):raise ValueError('Bad COFF string table')
        self.syms={}
        j=0
        while j<nn:
            name,val,sn,_,_,aux=struct.unpack_from('<8sIhHBB',data,sp+18*j)
            if name[:4]==b'\0'*4:
                i=st+int.from_bytes(name[4:],'little')
                name=data[i:data.index(0,i)]
            else:name=name.split(b'\0')[0]
            if sn>0:self.syms.setdefault(name,[]).append((sn,val))
            j+=1+aux
        entries=[]
        for j in range(ns):
            name,_,_,size,start,roff,_,nr,_,_=struct.unpack_from('<8sIIIIIIHHI',data,off+20+op+j*40)
            if name.rstrip(b'\0')==b'.text':
                entries.append((j+1,start,size,roff,nr))
        self.sn,self.start,size,roff,nr=one(entries,'COFF .text')
        self.text=data[self.start:self.start+size]
        if not size or len(self.text)!=size:raise ValueError('Invalid text span')
        self.fix=[]
        for j in range(nr):
            pos,_,kind=struct.unpack_from('<IIH',data,roff+j*10)
            if kind not in (6,20) or pos+4>size:raise ValueError('Unexpected relocation')
            self.fix.append(pos)
    def address(self,symbol):
        return one([v for sn,v in self.syms.get(symbol,[]) if sn==self.sn],symbol)
def verify(pe,path,symbol):
    obj=Coff(path,False)
    pos=pe.address(symbol)-obj.address(symbol)
    n=len(obj.text)
    if pos<0 or pos+n>len(pe.text):raise ValueError(f'{path.name} section outside PE')
    a=bytearray(obj.text)
    b=bytearray(pe.text[pos:pos+n])
    for k in obj.fix:a[k:k+4]=b[k:k+4]=bytes(4)
    if a!=b:
        i=next(i for i in range(n) if a[i]!=b[i])
        raise ValueError(f'{path.name} mismatch at object .text+{i:#x}')
    print('MATCH',path.name,'bytes',n-4*len(obj.fix),'relocations',len(obj.fix),'SHA256',sha(obj.data))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pe',type=Path)
    p.add_argument('decoder',type=Path)
    p.add_argument('motion',type=Path)
    p.add_argument('hpel',type=Path)
    a=p.parse_args()
    pe=Coff(a.pe,True)
    print(a.pe.name,'SHA256',sha(pe.data))
    verify(pe,a.decoder,b'_mpeg4_decode_mb')
    verify(pe,a.motion,b'_ff_mpv_motion')
    verify(pe,a.hpel,b'_ff_hpeldsp_init_x86')
