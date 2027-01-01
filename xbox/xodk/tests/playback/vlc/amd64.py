# SPDX-License-Identifier: LGPL-2.1-or-later
from pathlib import Path
import sys,subprocess
here=Path(__file__).resolve().parent
def adapt(text):
    text=text.replace('#if defined(__i386__)\n    __asm__ volatile(', '#if defined(__i386__) || defined(__x86_64__)\n    __asm__ volatile(')
    for field in ('src','table','dst','scan'):
        text=text.replace('movl %['+field+'], %%e','movq %['+field+'], %%r')
    for addr in ['%%esi,%%eax','%%ebx,%%eax,4','%%ebx,%%esi,4','%%ebx,%%ecx,4','%%ecx,%%edx','%%ebx,%%ecx,2']:
        text=text.replace('('+addr+')','('+addr.replace('%%e','%%r')+')')
    return text
