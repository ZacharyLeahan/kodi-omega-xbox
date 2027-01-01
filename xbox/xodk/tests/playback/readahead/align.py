# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import sys
def apply(f):
 t=f.read_text()
 def sub(a,b):
  nonlocal t
  assert t.count(a)==1
  t=t.replace(a,b)
 sub('  std::unique_ptr<uint8_t[]> m_bytes{new uint8_t[Capacity]};','''  // Keep FATX offsets and target addresses aligned on the long run.
  // The first tiny read following a random seek reaches the next page.
  // This still uses the buffered file and preserves the trailing short read.
  static constexpr size_t Page = (Capacity % 4096 == 0 && Chunk % 4096 == 0) ? 4096 : 1;
  std::unique_ptr<uint8_t[]> m_storage{new uint8_t[Capacity + Page - 1]};
  uint8_t* const m_bytes{reinterpret_cast<uint8_t*>(
      (reinterpret_cast<uintptr_t>(m_storage.get()) + Page - 1) & ~uintptr_t(Page - 1))};''')
 sub('      const auto count = size_t(std::min<int64_t>(m_size - offset, std::min(Chunk, Capacity - tail)));','''      const size_t piece = offset % Page ? Page - size_t(offset % Page) : Chunk;
      const auto count = size_t(std::min<int64_t>(m_size - offset, std::min(piece, Capacity - tail)));''')
 sub('      m_first = m_used = 0;', '      m_first = size_t(target % Page);\n      m_used = 0;')
 assert t.count('m_bytes.get()')==3
 f.write_text(t.replace('m_bytes.get()', 'm_bytes'))
if __name__=='__main__':apply(Path(sys.argv[1])/'xbmc/cores/DiskAhead.h')
