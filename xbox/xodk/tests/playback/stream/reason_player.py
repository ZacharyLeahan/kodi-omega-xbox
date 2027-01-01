# SPDX-License-Identifier: GPL-2.0-or-later
"""Classify preparation errors without logging IDs, text, URLs or credentials."""
from pathlib import Path
import argparse
from classify import generate as basic

def build(t,probe):
    # The outgoing request is copied unchanged from the exact input header.
    base=basic(t,'reason')
    fn=probe[probe.index('inline nlohmann::json Player('):probe.index('struct Source')]
    old='    throw std::runtime_error("This video is unavailable.");'
    assert fn.count(old)==1
    fn=fn.replace('inline nlohmann::json Player(', 'static nlohmann::json ObservedPlayer(')
    fn=fn.replace(old,r'''  {
    auto status=response["playabilityStatus"]["status"];
    unsigned state=199;
    if(status=="LOGIN_REQUIRED") state=110;
    else if(status=="UNPLAYABLE") state=111;
    else if(status=="ERROR") state=112;
    else if(status=="CONTENT_CHECK_REQUIRED") state=113;
    else if(status=="AGE_CHECK_REQUIRED") state=114;
    else if(status=="LIVE_STREAM_OFFLINE") state=115;
    else if(status=="OK") state=116; // wrong requested video
    else if(status.is_null()) state=117;
    if(auto* f=std::fopen("Q:\\yt-cost.log","a")) {
      std::fprintf(f,"failure step=2 code=%u\n",state);
      std::fclose(f);
    }
    throw std::runtime_error("This video is unavailable.");
  }''')
    marker='Prepared Prepare(const std::string& id'
    assert base.count(marker)==1 and base.count('auto formats = Player(')==1
    return base.replace(marker,fn+marker).replace('auto formats = Player(','auto formats = ObservedPlayer(')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',type=Path)
    p.add_argument('header',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    text=build(a.file.read_text(),a.header.read_text())
    with a.output.open('x',newline='\n') as f:f.write(text)
