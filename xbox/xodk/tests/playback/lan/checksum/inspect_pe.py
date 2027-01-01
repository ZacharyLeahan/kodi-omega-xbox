# SPDX-License-Identifier: BSD-3-Clause
"""Check checksum selection and the receive call path in an unstripped i686 PE."""
from pathlib import Path
import argparse
import json
import re
import subprocess

BASIC=("_ip_chksum_pseudo", "_inet_cksum_pseudo_base")
NET=("_tcp_input","_lwip_recv_tcp","_pbuf_copy_partial","_memcpy","_tcpip_thread",
     "_xodk_lwip_lock_core","_memp_malloc_pool","_memp_free_pool","_sys_arch_mbox_fetch",
     "_sys_mbox_trypost","_netconn_recv_tcp_pbuf_flags","_tcp_send_empty_ack")


def inspect(path, tool, mode, full=True):
    targets=BASIC + (NET if full else ()) + (("_omega_rx_payload",) if mode in ("hint","bare") else ())
    dis=subprocess.check_output([tool,'-d','--no-show-raw-insn',
        '--disassemble-symbols='+','.join(targets),path],text=True,errors='replace',timeout=35)
    blocks={}
    for match in re.finditer(r'(?ms)^([0-9A-Fa-f]+) <([^>]+)>:\s*\n(.*?)(?=^[0-9a-fA-F]+ <|\Z)',dis):
        blocks[int(match[1],16)]=(match[2],match[3])
    def address(name):
        hits=[a for a,(s,_) in blocks.items() if s==name]
        if len(hits)!=1: raise ValueError(f"expected a single {name}")
        return hits[0]
    def target(parent,child):
        body=blocks[parent][1]
        hits=re.findall(r'(?:calll?|jmp)\s+0x([0-9a-f]+)\s+<'+re.escape(child)+r'>',body)
        if len(hits)!=1: raise ValueError(f"check {blocks[parent][0]} to {child} linkage")
        pc=int(hits[0],16)
        if pc not in blocks or blocks[pc][0]!=child: raise ValueError("unresolved call")
        return pc
    root=address(BASIC[0])
    base=target(root,BASIC[1])
    result={BASIC[0]:hex(root),BASIC[1]:hex(base)}
    c=blocks[base][1]
    if mode in ('hint','bare'):
        body=target(base,'_omega_rx_payload')
        if body!=address('_omega_rx_payload'): raise ValueError("wrong payload route")
        payload=blocks[body][1]
        if ('prefetcht0' in payload)!=(mode=='hint') or payload.count("adcl")<8:
            raise ValueError("wrong checksum control")
        result['_omega_rx_payload']=hex(body)
    elif '_omega_rx_payload' in c or (c.count("adcl")>=2)!=(mode=='ref3'):
        raise ValueError("unexpected checksum route")
    elif mode=='stock':
        if not re.search(r'movzwl\s+\(%\w+\),',c):
            raise ValueError("stock 16-bit load missing")
    if full:
        if target(address('_tcp_input'),'_ip_chksum_pseudo')!=root:
            raise ValueError("TCP validation does not call this checksum")
        target(address('_lwip_recv_tcp'),'_pbuf_copy_partial')
        target(address('_pbuf_copy_partial'),'_memcpy')
        for name in NET: result[name]=hex(address(name))
        if 'movsl' not in blocks[address('_memcpy')][1]:
            raise ValueError("unexpected runtime copy implementation")
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pe',type=Path)
    p.add_argument('--objdump',default='llvm-objdump')
    p.add_argument('--mode',choices=('stock','hint','bare','ref3'),required=True)
    p.add_argument('--checksum-only',action='store_true',help='test harness without the full networking stack')
    a=p.parse_args()
    print(json.dumps(inspect(a.pe,a.objdump,a.mode,not a.checksum_only),indent=2))
