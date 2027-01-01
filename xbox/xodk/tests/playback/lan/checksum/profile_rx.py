# SPDX-License-Identifier: BSD-3-Clause
"""Read XODK CPU sample stacks offline and separate self samples by path."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

LEVELS=['title passive','title dispatch+','kernel passive/APC','kernel dispatch','kernel above dispatch','OXOS extension']
KNOWN=('tcpip_thread','main','SDLAudioP15','Omega LAN movie','Omega disk reader')


def bucket(symbol, caller):
    s=symbol.lstrip('_')
    if symbol.startswith('(kernel,'): return 'kernel'
    if s in ('memcpy','memmove'):
        # The second entry is a sampled-stack hint rather than a proven call.
        if 'pbuf_copy' in caller or 'lwip_recv' in caller: return 'copy ~socket'
        if 'FrameReceived' in caller: return 'copy ~shared NIC'
        if 'DiskAhead' in caller: return 'copy ~disk ring'
        if 'CXboxHttpFile' in caller: return 'copy ~HTTP ring'
        if 'avio_read' in caller or 'fill_buffer' in caller: return 'copy ~AVIO'
        if 'edge_mc' in caller: return 'copy ~prediction'
        return 'copy ~other'
    if 'omega_rx_payload' in s or re.search(r'^(?:ip6?|inet|lwip_standard)_ch?k?sum',s):
        return 'checksum'
    if 'network::nic::' in s or '7network3nic' in s:
        if any(x in s for x in ('FrameReceived','SharedReceive','SharedTransmit','SendWaitingFrames','FrameSent')):
            return 'shared NIC'
        if 'RunDeferredWork' in s or 'ServiceInterrupt' in s: return 'direct NIC IRQ'
        return 'NIC interface'
    if s.startswith(('xodk_lwip_malloc','xodk_lwip_free','memp_','mem_malloc','mem_free','pbuf_alloc','pbuf_free')):
        return 'lwIP memory'
    if s.startswith(('sys_arch_','sys_mbox_','sys_sem_','xodk_lwip_lock_core','xodk_lwip_unlock_core')):
        return 'mailbox and lock'
    if s.startswith(('tcp_','tcpip_','ip4_','ip6_','ethernet_','etharp_', 'xodk_lwip_filter','recv_tcp')):
        return 'network protocol'
    if s.startswith(('lwip_','netconn_','event_callback','pbuf_','xodk::network::','select_check_waiters')) or s in ('poll','recv','recvfrom'):
        return 'network API'
    if 'CXboxHttpFile' in s: return 'HTTP reader'
    if 'DiskAhead' in s: return 'disk reader'
    if s.startswith(('avio_','ffio_','mov_read_','fill_buffer','av_read_frame')): return 'demux'
    if s.startswith(('mpeg4_decode','ff_simple_idct','ff_h263','decode_slice','xbox_floor','xbox_put')):
        return 'selected Part 2 decode'
    if s.startswith(('divdi3','udivdi3')) or 'steady_clock::now' in s: return 'division and clock'
    if s.startswith(('xodk::profile::','xodk::graphics::gl::profile')): return 'profiler'
    return 'other'


def analyze(raw):
    t=json.loads(raw)
    if t.get('format')!='xodk-profile' or t.get('version')!=1:
        raise ValueError('Expected an XODK v1 profile')
    c=t['cpuSamples']
    if c.get('dropped') or t.get('overwritten'):
        raise ValueError('Dropped samples or overwritten events, repeat recording')
    stamps=c['samples']
    n=len(stamps)
    if n<2 or n!=len(c['levels']) or n!=len(c['eips']):
        raise ValueError('Incomplete CPU sample streams')
    names=t['names']
    stacks=[[names[k] for k in ids] for ids in c['stacks']]
    ctr=c.get('counters',{})
    metrics=ctr.get('events',[])
    delta=ctr.get('deltas',[])
    if metrics and (len(delta)!=n or any(len(row)!=len(metrics) for row in delta)):
        raise ValueError('Incomplete counter stream')
    by=defaultdict(Counter)
    passive=defaultdict(Counter)
    levels=Counter()
    split=defaultdict(Counter)
    tick0=stamps[0][0]
    tick1=stamps[-1][0]
    seconds=(tick1-tick0)/t['cyclesPerSecond']
    ids={row[0]:row[1] for row in t['threads']}
    switches=Counter(r[2] for r in t['switches'] if tick0<=r[0]<=tick1)
    for i,(_,thread,index) in enumerate(stamps):
        s=stacks[index]
        if not 0<=c['levels'][i]<len(LEVELS):
            raise ValueError('Unknown sample level')
        level=LEVELS[c['levels'][i]]
        key=bucket(s[0] if s else '',s[1] if len(s)>1 else '')
        if level.startswith('kernel') or level=='OXOS extension': key=level
        by[key]['samples']+=1
        for k,event in enumerate(metrics): by[key][event]+=delta[i][k]
        levels[level]+=1
        split[thread][level]+=1
        if level=='title passive': passive[thread][key]+=1
    threads=[]
    for thread in sorted(split,key=lambda x:-sum(split[x].values())):
        label=ids.get(thread)
        if label not in KNOWN: label='unnamed '+str(len(threads)+1)
        threads.append(dict(thread=label,levels=split[thread],passive=passive[thread],switches_in=switches[thread]))
    groups={}
    for key in sorted(by,key=lambda x:-by[x]['samples']):
        groups[key]=dict(pct=round(100*by[key]['samples']/n,3),**by[key])
    return dict(profile_sha256=hashlib.sha256(raw).hexdigest(),seconds=round(seconds,5),
                hz=c['hz'],mode=c.get('mode'),samples=n,levels=levels,groups=groups,threads=threads)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('profile',nargs='+',type=Path)
    p.add_argument('--json',action='store_true')
    a=p.parse_args()
    for path in a.profile:
        r=analyze(path.read_bytes())
        if a.json:
            print(json.dumps(r,separators=(',',':')))
            continue
        print(r['profile_sha256'][:12],r['seconds'],'s',r['hz'],'Hz',r['samples'],'samples')
        for k,v in r['groups'].items():
            print(f"{k:28s} {v['samples']:6d} {v['pct']:6.2f}%")
        for row in r['threads']:
            if row['passive']:
                print(row['thread'],'title passive',dict(row['passive']),'switches in',row['switches_in'])


if __name__=='__main__':
    main()
