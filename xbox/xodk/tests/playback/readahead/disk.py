# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import sys,shutil
d=Path(sys.argv[1])/'xbmc/cores'
shutil.copyfile(Path(__file__).with_name('DiskAhead.h'),d/'DiskAhead.h')
p=d/'XboxMP4.h'
s=p.read_text()
assert s.count('class CXboxMP4\n{')==1
p.write_text(s.replace('class CXboxMP4\n{','''#include "DiskAhead.h"
namespace XFILE { class CFile; }
class CXboxMP4
{
  std::unique_ptr<DiskAhead<XFILE::CFile>> m_disk;'''))
p=d/'XboxMP4.cpp'
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
edit('using namespace XboxFFmpeg;', '''using namespace XboxFFmpeg;
#include <xodk/runtime/memory.hpp>
namespace
{
using Disk = DiskAhead<XFILE::CFile>;
int ReadDisk(void* opaque, uint8_t* data, int size)
{
  const auto n = static_cast<Disk*>(opaque)->Read(data, size);
  return n > 0 ? n : n == 0 ? AVERROR_EOF : AVERROR(EIO);
}
int64_t SeekDisk(void* opaque, int64_t offset, int whence)
{
  auto& disk = *static_cast<Disk*>(opaque);
  whence &= ~AVSEEK_FORCE;
  if (whence == AVSEEK_SIZE) return disk.Size();
  auto pos = disk.Seek(offset, whence);
  return pos < 0 ? AVERROR(EIO) : pos;
}
}''')
edit('  avio_context_free(&m_io);','  avio_context_free(&m_io);\n  m_disk.reset();')
edit('  auto* buffer = static_cast<uint8_t*>(av_malloc(65536));',r'''  const auto bytes = m_stream ? int64_t(-1) : p.m_file.GetLength();
  // Keep HTTP and small or memory-constrained inputs on their existing paths.
  if (!m_stream && bytes >= 8 * 1024 * 1024 && path.size() > 3 &&
      path[1] == ':' && (path[2] == '\\' || path[2] == '/') &&
      xodk::runtime::memory::GetAvailableMemoryBytes() > 40u * 1024 * 1024 &&
      p.m_file.GetPosition() == 0)
  {
    try { m_disk = std::make_unique<Disk>(p.m_file, bytes); }
    catch (...) { m_disk.reset(); }
  }
  auto* buffer = static_cast<uint8_t*>(av_malloc(65536));''')
edit('    m_io = avio_alloc_context(buffer, 65536, 0, &p.m_file, Read, nullptr, Seek);', '''  if (m_disk)
    m_io = avio_alloc_context(buffer, 65536, 0, m_disk.get(), ReadDisk, nullptr, SeekDisk);
  else
    m_io = avio_alloc_context(buffer, 65536, 0, &p.m_file, Read, nullptr, Seek);''')
edit('path, p.m_file.GetLength());','path, bytes);')
edit('p.m_file.GetLength() > INT32_MAX)','bytes > INT32_MAX)')
if 'ma::data;' in s:edit('a[ma::SOURCE]=!!m_stream;', 'a[ma::SOURCE]=m_disk ? 2 : !!m_stream;')
p.write_text(s)
