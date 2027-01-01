# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import sys
p=Path(sys.argv[1])/'xbmc/cores/XboxMP4.cpp'
s=p.read_text()
f='m_io = avio_alloc_context(buffer, 65536, 0, &p.m_file, Read, nullptr, Seek);'
assert s.count(f)==1
size=32768 if 'Small' in sys.argv[2] else 131072 if 'Big' in sys.argv[2] else 65536
s=s.replace(f,f.replace('Read,','ReadMovie,'))
s=s.replace('using namespace XboxFFmpeg;',f'''using namespace XboxFFmpeg;
namespace
{{
int ReadMovie(void* input, uint8_t* data, int size)
{{
  // MOV can enlarge the AVIO cache to twice the largest inter-stream
  // offset. CFile reads the entire request. Return a bounded positive
  // chunk so the decoder can keep audio and pictures moving between reads.
  return XboxFFmpeg::Read(input, data, std::min(size, {size}));
}}
}}''')
if 'ma::data;' in s:
 s=s.replace('a[ma::RUNMS]=ma::now();', 'a[ma::RESERVED]=m_io->buffer_size; a[ma::RUNMS]=ma::now();')
 s=s.replace('a[ma::RESERVED]', 'a[ma::DETOUR]')
p.write_text(s)
