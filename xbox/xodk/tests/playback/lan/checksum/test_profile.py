# SPDX-License-Identifier: BSD-3-Clause
"""Synthetic profile regression, offline only."""
import json
import unittest
from profile_rx import analyze, bucket


def raw(**changes):
    sample=dict(hz=500,mode='title',samples=[[2*i,11,i] for i in range(7)],
                stacks=[[0],[1,2],[3],[0],[0],[0],[0]],
                levels=[0,0,1,2,3,4,5],eips=list(range(7)),
                counters=dict(events=['a','b'],deltas=[[5,3]]*7))
    sample.update(changes)
    data=dict(format='xodk-profile',version=1,cyclesPerSecond=1000,
              names=['inet_cksum_pseudo_base','_memcpy','pbuf_copy_partial',
                     'xodk::network::nic::RunDeferredWork'],
              threads=[[11,'tcpip_thread']],switches=[[1,22,11],[13,22,11]],
              cpuSamples=sample)
    return json.dumps(data).encode()


class Parser(unittest.TestCase):
    def test_groups(self):
        r=analyze(raw())
        self.assertEqual(r['seconds'],0.012)
        self.assertEqual(len(r['levels']),6)
        self.assertEqual(set(r['groups']),{'checksum','copy ~socket','direct NIC IRQ',
                         'kernel passive/APC','kernel dispatch','kernel above dispatch','OXOS extension'})
        self.assertEqual(sum(g['a'] for g in r['groups'].values()),35)
        self.assertEqual(r['threads'][0]['switches_in'],1)
        self.assertEqual(r['threads'][0]['passive'],{'checksum':1,'copy ~socket':1})

    def test_symbols(self):
        self.assertEqual(bucket('_omega_rx_payload',''),'checksum')
        self.assertEqual(bucket('_lwip_standard_chksum',''),'checksum')
        self.assertEqual(bucket('_ip_chksum_pseudo',''),'checksum')
        self.assertEqual(bucket('_ip6_chksum_pseudo_partial',''),'checksum')
        self.assertEqual(bucket('xodk::network::nic::FrameReceived',''),'shared NIC')
        self.assertEqual(bucket('memcpy','FrameReceived'),'copy ~shared NIC')
        self.assertEqual(bucket('memmove','CXboxHttpFile::Read'),'copy ~HTTP ring')
        self.assertEqual(bucket('_memcpy','DiskAhead::Read'),'copy ~disk ring')

    def test_rejections(self):
        for args in [dict(levels=[-1]*7),dict(eips=[]),dict(dropped=1),
                     dict(counters=dict(events=['a'],deltas=[[1]]*6))]:
            with self.assertRaises(ValueError):
                analyze(raw(**args))
        with self.assertRaises(ValueError):
            analyze(raw().replace(b'"version": 1',b'"overwritten": 1, "version": 1'))


if __name__=='__main__':
    unittest.main()
