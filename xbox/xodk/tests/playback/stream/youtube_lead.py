# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate one optional YouTube scheduling candidate on a disposable measured stage."""
from pathlib import Path
import argparse

def generate(source, mode):
    def one(text, old, new):
        if text.count(old)!=1:
            raise ValueError('unexpected marker '+old[:50])
        return text.replace(old,new)
    if mode=='control':
        return source
    if mode not in ('turn','cover','both','lead'):
        raise ValueError(mode)
    marker='bool CXboxMP4::Run(CXboxPlaybackHost& p)\n{'
    text=one(source,marker,marker+'''
  const bool ytClock = m_stream && m_audio && p.m_rate > 0 &&
                       (p.m_height == 480 || p.m_height == 720) &&
                       m_frameRate >= 23.0 && m_frameRate <= 30.01 &&
                       (m_stream->decodeMode == KODI::Xbox::YouTube::DecodeMode::Fast ||
                        m_stream->decodeMode == KODI::Xbox::YouTube::DecodeMode::Normal);''')
    if mode in ('turn','both','lead'):
        text=one(text,'if (!m_stream && p.m_width >= 960)',
                 'if ((!m_stream && p.m_width >= 960) || ytClock)')
    if mode in ('cover','both','lead'):
        text=one(text,'''const double coverage = !m_stream && m_audio && m_pictureLimit >= 12 && p.m_rate > 0''',
                 '''const double coverage = (ytClock || (!m_stream && m_audio && m_pictureLimit >= 12 && p.m_rate > 0))''')
    if mode=='lead':
        text=one(text,'''        m_pictureLimit = 10;
        prebuffer = p.m_rate / 6;
        highWater = p.m_rate / 4;''','''        m_pictureLimit = 10;
        prebuffer = p.m_rate / 6;
        highWater = p.m_rate / 4;
        // Restrict the extra queue on the upgraded guest to 720p Fast.
        // Keep the existing DMA budget, spare RAM and pitch.
        if (ytClock && p.m_height == 720 &&
            m_stream->decodeMode == KODI::Xbox::YouTube::DecodeMode::Fast &&
            memory.availPhys > 48 * 1024 * 1024 &&
            KODI::MEMORY::TitleMemoryBudget(memory) >= 96 * 1024 * 1024 &&
            memory.availPhys / 2 / frameBytes >= 15)
        {
          m_pictureLimit = 15;
          highWater = static_cast<unsigned>(p.m_rate * (11.0 / m_frameRate));
          prebuffer = highWater * 9 / 10;
        }''')
    return text

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('mode',choices=('control','turn','cover','both','lead'))
    a=p.parse_args()
    data=generate(a.input.read_text(),a.mode)
    with a.output.open('x',newline='\n') as f:f.write(data)
