# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build decoding test around the supplied minimal H.264-only host reference."""
import os,sys,subprocess,shlex,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
here=Path(__file__).resolve().parent
host=Path(os.environ['FFMPEG_HOST']).resolve()
out=Path(os.environ['MOVIE_TEST_OUT']).resolve()
out.mkdir(exist_ok=True,parents=True)
def config():
    for conf in ('config.h','config_components.h'):
        t=(host/conf).read_text()
        for name in 'MPEG4_DECODER H263_DECODER BLOCKDSP H263DSP HPELDSP MPEGVIDEO MPEGVIDEODEC QPELDSP MPEG_ER'.split():
            t=t.replace(f'#define CONFIG_{name} 0',f'#define CONFIG_{name} 1')
        (out/conf).write_text(t)
cc=['gcc','-O3','-DHAVE_AV_CONFIG_H','-Wno-deprecated-declarations','-std=c17','-U__STRICT_ANSI__','-D_ISOC11_SOURCE','-D_FILE_OFFSET_BITS=64','-D_LARGEFILE_SOURCE','-DWIN32_LEAN_AND_MEAN','-D__USE_MINGW_ANSI_STDIO=1','-D_POSIX_C_SOURCE=200112','-D_XOPEN_SOURCE=600','-DPIC','-I'+out.as_posix(),'-I'+host.as_posix(),'-I'+host.as_posix()+'/libavcodec','-I'+host.as_posix()+'/compat/stdbit']
deps='blockdsp h263dsp hpeldsp mpegvideo rl mpegvideo_motion mpegvideo_unquantize mpegvideodata mpegpicture to_upper4 mpegvideo_dec mpegutils qpeldsp h263dec h263 ituh263dec mpeg4video h263data mpeg4videodsp xvididct x86/mpegvideo x86/mpeg4videodsp mpeg_er'.split()
def build_one(name):
    p=host/'libavcodec'/(name+'.c')
    o=out/(name.replace('/','_')+'.o')
    if not o.exists():subprocess.run([*cc,'-c',p,'-o',o],check=True)
    return o
def link(name,src,flags=[]):
    libs=[host/lib/(lib+'.a') for lib in ('libavformat','libavcodec','libavutil')]
    config()
    if '#define CONFIG_MPEG4_DECODER 1' in (host/'config_components.h').read_text():
        objs=[]
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:objs=list(pool.map(build_one,deps))
    subprocess.run([*cc,*flags,here/'decode.c',src,*objs,*libs,'-lm','-latomic','-lole32','-luser32','-lbcrypt','-o',out/(name+'.exe')],check=True)
