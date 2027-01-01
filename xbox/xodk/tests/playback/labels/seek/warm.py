# SPDX-License-Identifier: GPL-2.0-or-later
"""Opt-in local movie seek threshold for a pre-staged measurement image."""
from pathlib import Path
import argparse

def generate(t,mode):
    if mode=='control':
        return t
    if mode!='warm':
        raise ValueError(mode)
    old='    if (!running && (!m_audio || queued >= prebuffer || eof)) {'
    if t.count(old)!=1 or 'std::make_unique<Disk>' not in t:
        raise ValueError('incompatible player')
    return t.replace(old,'''    // Isolated trial. Keep ordinary Open, stalled reads, pause and network
    // policy unchanged. Only a local post-seek with enough preroll can start
    // sooner. Continue filling to the original target during playback.
    const bool warmSeek = !running && seekPictureNeeded && m_disk && m_audio &&
        m_video->codec_id == AV_CODEC_ID_MPEG4 && m_pictureLimit >= 12 &&
        m_frameRate >= 23.0 && m_frameRate <= 30.01 && m_pictures.size() >= 2 &&
        p.m_rate >= 32000 && queued >= static_cast<unsigned>(p.m_rate / 10);
    if (!running && (!m_audio || queued >= prebuffer || warmSeek || eof)) {''')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    data=generate(a.input.read_text(),'warm')
    with a.output.open('x',newline='\n') as f:f.write(data)
