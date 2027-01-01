# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import sys
file=Path(sys.argv[1])/'xbmc/cores/XboxMP4.cpp'
t=file.read_text()
entry='bool CXboxMP4::Run(CXboxPlaybackHost& p)\n{'
assert t.count(entry)==1
t=t.replace(entry,'''#include <xodk/runtime/threads.h>
'''+entry+'''
  // This disposable thread decodes a single title. Let the render thread
  // wake promptly without changing the mixer or any persistent GUI thread.
  if (!m_stream && p.m_width >= 960)
    xodk_runtime_set_current_thread_priority(XODK_RUNTIME_THREAD_PRIORITY_BELOW_NORMAL);
''')
file.write_text(t)
