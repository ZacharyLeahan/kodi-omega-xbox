# SPDX-License-Identifier: LGPL-2.1-or-later
from strip import build,asm,clobbers
def rolling(n,phase,avg):
    code=['.p2align 4','1:','mov ebx,esi','mov edx,edi']
    for k in range(5):
        code+=[f'movq mm{k},[esi+{2*n*k}]']
    if n==16:code+=['mov ah,2','2:']
    for j in range(10 if n==16 else 8):
        a,b,c,d,e,f=(f'mm{(j+i)%6}' for i in range(6))
        center=c if phase==1 else d
        code+=[f'movq mm6,{b}',f'movq {f},[esi+{2*n*(j%6+5)}]',
               f'paddw mm6,{e}',f'movq mm7,{c}',f'paddw {a},{f}',f'paddw mm7,{d}',
               f'psubw {a},mm6',f'psraw {a},2',f'psubw {a},mm6',f'movq mm6,{center}',
               f'paddsw {a},mm7','psraw mm6,5',f'psraw {a},2',f'paddw {a},mm7',
               f'psraw {a},6',f'packuswb {a},mm6',f'pshufw mm7,{a},0xee',f'pavgb {a},mm7']
        if avg:code+=['movd mm6,[edi]',f'pavgb {a},mm6']
        code+=[f'movd [edi],{a}','add edi,ecx']
        if j==5:
            code+=[f'add esi,{2*n*6}']
            if n==16:code+=['dec ah','jnz 2b']
    code+=['lea esi,[ebx+8]','lea edi,[edx+4]','dec al','jnz 1b','emms']
    return f'''    int16_t *cur=tmp; int groups={n//4};
    __asm__ volatile({asm(code)}
        : "+D"(d),"+S"(cur),"+a"(groups) : "c"(s) : "edx","ebx",{clobbers});
'''
if __name__=='__main__':build('rolling',rolling)
