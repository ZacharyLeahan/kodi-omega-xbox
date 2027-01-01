# SPDX-License-Identifier: GPL-2.0-or-later
# Append ONLY an error stage and known numeric result on failed preparation.
def generate(t,mode):
    assert mode=='reason'
    marker='  auto session = std::make_shared<Session>();'
    assert t.count(marker)==1
    t=t.replace(marker,'''  unsigned step = 1;
  try {
'''+marker)
    t=t.replace('  auto formats = Player(', '  step = 2;\n  auto formats = Player(')
    t=t.replace('  if (cancelled && *cancelled)', '  step = 3;\n  if (cancelled && *cancelled)')
    end='  throw std::runtime_error("Requested H.264 resolution unavailable.");'
    assert t.count(end)==1
    return t.replace(end, end+r'''
  } catch (const std::exception& e) {
    unsigned reason = 999;
    for (unsigned i=1;i<=unsigned(tls::Result::CERTIFICATE_PIN_MISMATCH);++i)
      if (!std::strcmp(e.what(), tls::DescribeResult(static_cast<tls::Result>(i))))
        reason=i;
    if (!std::strcmp(e.what(),"This video is unavailable.")) reason=101;
    if (!std::strcmp(e.what(),"Requested H.264 resolution unavailable.")) reason=102;
    if (!std::strcmp(e.what(),"Invalid YouTube response.")) reason=103;
    if (!std::strcmp(e.what(),"Player response exceeded limits.")) reason=104;
    if (!std::strcmp(e.what(),"No supported 240p video and AAC audio for this selection.")) reason=105;
    if (!std::strncmp(e.what(),"Unexpected range response",25)) reason=106;
    if (auto* f = std::fopen("Q:\\yt-cost.log","a")) {
      std::fprintf(f,"failure step=%u code=%u\n",step,reason);
      std::fclose(f);
    }
    throw;
  }''')
