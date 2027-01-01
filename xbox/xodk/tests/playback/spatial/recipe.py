# SPDX-License-Identifier: GPL-2.0-or-later
"""Reproduce and compare the n9.1 CABAC spatial B_SKIP experiment on Windows."""
from pathlib import Path
import argparse,hashlib,os,subprocess,csv,sys,struct,shutil

HERE=Path(__file__).resolve().parent
def require_env(key):
    if key not in os.environ: raise ValueError("Set "+key)
    return Path(os.environ[key]).resolve(strict=True)

def run(*args,**opts):
    code=opts.pop('code',False)
    if args[0] in ('gcc','g++'):args=(MINGW/(args[0]+'.exe'),*args[1:])
    r=subprocess.run(args,cwd=W,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                     creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,
                     text=True,errors='replace',**opts)
    if code:return r.returncode
    if r.returncode:
        print(r.stderr[:1750],flush=True)
        raise RuntimeError(f'{args[0]} returned {r.returncode}')
    return r.stdout
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rep(text,old,new):
    if text.count(old)!=1:raise RuntimeError('expected one '+old[:35])
    return text.replace(old,new)
def generate():
    text=(CFG/'mvfast.h').read_text()
    text=rep(text,'av_unused static void decode_mb_skip',
               '#include "spatial.inc"\n\nav_unused static void decode_mb_skip')
    text=rep(text,'    memset(h->non_zero_count[mb_xy], 0, 48);','''    memset(h->non_zero_count[mb_xy], 0, 48);
    AVC_HIT(0);
    if (sl->slice_type_nos==AV_PICTURE_TYPE_B) {
        AVC_HIT(1);
        mb_type=avc_spatial(h,sl);
        if (mb_type) goto xb_finished;
    }''')
    text=rep(text,'    h->cur_pic.mb_type[mb_xy]      = mb_type;', 'xb_finished:\n    h->cur_pic.mb_type[mb_xy]      = mb_type;')
    (W/'mvfast.h').write_text(text,newline='\n')
    (W/'rows.h').write_bytes((CFG/'rows.h').read_bytes())
    (W/'spatial.c').write_bytes((CFG/'fastcache.c').read_bytes())

def generate_host():
    source=rep((HOST/'libavcodec/h264_cabac.c').read_text(),'            decode_mb_skip(h, sl);','''            decode_mb_skip(h, sl);
            {
                extern void avc_trace_append(const void*, int);
                const int type=h->cur_pic.mb_type[mb_xy];
                avc_trace_append(&type,sizeof(type));
                for (int list=0;list<sl->list_count;list++) {
                    if (!USES_LIST(type,list)) continue;
                    avc_trace_append(h->cur_pic.ref_index[list]+mb_xy*4,4);
                    avc_trace_append(sl->mvd_table[list]+h->mb2br_xy[mb_xy],16);
                    for(int y=0;y<4;y++)
                        avc_trace_append(h->cur_pic.motion_val[list]+h->mb2b_xy[mb_xy]+y*h->b_stride,16);
                }
            }''')
    (W/'traced.c').write_text(source)
    host=rep(source,'#include "h264_mvpred.h"',
        '#include "rows.h"\n#include "mvfast.h"')
    (W/'candidate.c').write_text(host)
    s=(LAY/'decode.c').read_text()
    s=rep(s,'    c->opaque=&t;', '''    if (getenv("FAST_MODE")) {
        c->skip_loop_filter=AVDISCARD_ALL;
        c->flags2|=AV_CODEC_FLAG2_FAST;
    }
    c->opaque=&t;''')
    s=rep(s,'int main(int argc,char **argv){','''static struct AVSHA* motion;
static unsigned long long motion_length;
void avc_trace_append(const void *src,int len)
{
    motion_length+=len;
    av_sha_update(motion,src,len);
}
int main(int argc,char **argv){''')
    s=s[:s.index('    decode(argv[1],count,0,')]+'''    motion=av_sha_alloc();
    CALL(av_sha_init(motion,256));
    decode(argv[1],count,atoi(argv[4]),NULL,result);
    av_sha_final(motion,control);
    av_free(motion);
    printf("%llu,",motion_length);
    for(int i=0;i<32;++i)printf("%02x",control[i]);
    puts("");
#ifdef AVC_STATS
    extern unsigned avc_stats[16];
    for(int i=0;i<10;i++)printf("%u,",avc_stats[i]);
#endif
    return 0;
}
'''
    (W/'suite.c').write_text(s)
def coff(path,section):
    data=path.read_bytes()
    machine,count=struct.unpack_from('<HH',data)
    assert machine==0x14c
    start,syms=struct.unpack_from('<II',data,8)
    strings=start+18*syms
    for i in range(count):
        key,size,offset=struct.unpack_from('<8s8xII',data,20+i*40)
        key=key.rstrip(b'\0')
        if key.startswith(b'/'):
            a=strings+int(key[1:])
            key=data[a:data.index(b'\0',a)]
        if key.decode()==section:return data[offset:offset+size]
    raise ValueError(section)

def text_hash(p):
    x=coff(Path(p),'.text')
    return len(x),hashlib.sha256(x).hexdigest()
def flags32():
    args='--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc -DXODK=1 -D_XBOX=1 -D_ISOC11_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE -D_XOPEN_SOURCE=600 -std=c17 -U__STRICT_ANSI__ -fomit-frame-pointer -O3 -fno-math-errno -fno-signed-zeros -mstack-alignment=16 -gline-tables-only -DHAVE_AV_CONFIG_H -DBUILDING_avcodec'.split()
    for d in ['include','include/stdlib','include/stdlib/c']:args+=['-isystem',XODK/d]
    args+=['-I',REF,'-I',REF/'libavcodec','-I',REF/'compat/stdbit','-mno-stackrealign']
    return args
def target():
    args=flags32()
    run(TOOLS/'clang.exe',*args,'-c','spatial.c','-o','spatial.o')
    def symbols(p):
        output=run(TOOLS/'llvm-nm.exe','-g',p)
        return sorted(tuple(x.split()[-2:]) for x in output.splitlines() if '.refptr' not in x)
    assert symbols('spatial.o')==symbols(CFG/'fastcache.o')
    if text_hash('spatial.o')!=(42098,'385b56e477eb1065e020330b2ecd90e3162e114b1a17dfbb4ef0b04a04a951b6'):
        print('WARNING: different machine code. Revalidate before use.')
    print('Target hash',sha('spatial.o'),'text',text_hash('spatial.o'),'control',text_hash(CFG/'fastcache.o'),flush=True)
    (W/'assembly.txt').write_text(run(TOOLS/'llvm-objdump.exe','-d','--x86-asm-syntax=intel','spatial.o'))
def i686():
    args=flags32()
    s=Path('spatial.c').read_text()
    Path('probe.c').write_text(s[:s.index('#include "mvfast.h"')]+'''#include "mvfast.h"
__attribute__((force_align_arg_pointer))
int probe_avc(const H264Context *h,H264SliceContext *sl) {return avc_spatial(h,sl);}
''')
    s=(REF/'libavcodec/h264_direct.c').read_text()
    Path('direct.c').write_text(s[:s.index('static int get_scale_factor(')]+s[s.index('static void await_reference_mb_row('):s.index('static void pred_temp_direct_motion(')]+'''
void ff_h264_pred_direct_motion(const H264Context *const h,H264SliceContext* sl,int* t){
    pred_spatial_direct_motion(h,sl,t);
}
''')
    for name,src in [('test32','check.c'),('probe','probe.c'),('direct','direct.c')]:
        extra=[] if name=='probe' else ['-fno-builtin','-mstackrealign','-mno-stack-arg-probe']
        run(TOOLS/'clang.exe',*args,*extra,'-ffunction-sections','-fdata-sections','-c',src,'-o',name+'.o')
    run(TOOLS/'lld-link.exe','/machine:x86','/nodefaultlib','/entry:entry','/safeseh:no',
        '/subsystem:console','/opt:ref','/out:check32.exe','probe.o','direct.o','test32.o')
    status=run(W/'check32.exe',code=True,timeout=120)
    if not 0x100000<status<=0x120000:raise ValueError('i686 exit '+hex(status))
    hits=status-0x100000
    helper=coff(Path('probe.o'),'.text$avc_spatial')
    candidate=coff(Path('spatial.o'),'.text')
    offset=candidate.find(helper)
    if not helper or offset<0 or candidate.count(helper)!=1:
        raise ValueError('Unverified helper code in target')
    print('i686 helper',len(helper),'bytes at',hex(offset),hashlib.sha256(helper).hexdigest())
    if hits!=70065: raise ValueError('Unexpected path counts')
    print('i686 131072 comparisons',hits,'hits',131072-hits,'fallbacks')
def compile_case(mode,pair=None):
    defs=['-D'+d for d in mode.split('+') if d]
    name='stock' if not mode else ('reference' if mode=='TRACE' else ('shadow' if 'AVC_SHADOW' in mode else 'avc'))
    flags=['gcc','-std=gnu17','-O3','-DPIC','-DHAVE_AV_CONFIG_H','-DBUILDING_avcodec','-I',HOST,
           '-I',HOST/'libavcodec','-I',HOST/'compat/stdbit']
    run('gcc','-std=gnu17','-O3','-I',HOST,*defs,'-c','suite.c','-o',name+'.o')
    extra=[]
    if mode:
        run(*flags,*defs,'-c','traced.c' if mode=='TRACE' else 'candidate.c','-o','hostavc.o')
        extra.append('hostavc.o')
    if pair:
        run(*flags,'-c',pair/'h264_mb.c','-o','hostpair.o')
        extra.append('hostpair.o')
        shutil.copyfile(name+'.o','combined.o')
        name='combined'
    variant=CONTROL
    run('g++','-std=c++17','-O2','-I',HOST,'-I',variant/'obj/hoststub','-I',variant,
        LAY/'decoder.cpp',name+'.o',*extra,HOST/'libavformat/libavformat.a',
        HOST/'libavcodec/libavcodec.a',HOST/'libavutil/libavutil.a','-lm','-latomic',
        '-lole32','-luser32','-lbcrypt','-o',name+'.exe')
def case(path,count,fast,mode=1,shadow=True,pair=False):
    reference=None
    if fast:env['FAST_MODE']='1'
    else:env.pop('FAST_MODE',None)
    for name in ['stock','reference','avc']+(['shadow'] if shadow else [])+(['combined'] if pair else []):
        source='-'
        raw=run(W/(name+'.exe'),path,str(count),source,str(mode)).splitlines()
        digest=raw[0].split(',')[-1]
        assert len(digest)==64
        size,vector=raw[1].split(',')
        if name=='stock':
            original=digest
        elif name=='reference':
            assert original==digest
            reference=(digest,size,vector)
        else:
            values=list(map(int,raw[2].rstrip(',').split(',')))
            print(path.stem,count,fast,mode,name,values,digest[:10],vector[:10],flush=True)
            assert reference==(digest,size,vector)
            assert int(size)>0 or values[0]==0
            if name=='avc': counts=values
            else:assert counts==values
    with Path('results.csv').open('a',newline='') as f:
        csv.writer(f,lineterminator='\n').writerow([path.stem,count,fast,mode,sha(path),*reference,int(shadow),*counts,int(pair)])


def stress(exe):
    for name,direct,slices,weight in [('slices','spatial',5,1),('temporal','temporal',1,1),('plain','spatial',1,0)]:
        path=W/(name+'.mp4')
        params=f'bframes=3:b-pyramid=normal:weightb={weight}:ref=4:direct={direct}:slices={slices}:scenecut=0'
        run(exe,'-v','error','-nostdin','-filter_threads','1','-threads','1','-f','lavfi','-i',
            'testsrc2=size=1280x720:rate=25:duration=4','-c:v','libx264','-preset','veryfast',
            '-threads','1','-pix_fmt','yuv420p','-crf','22','-profile:v','high','-x264-params',
            params,'-an','-n',path)
        yield path

def verify(directory,files):
    checks=dict(line.split()[::-1] for line in (HERE/'sources.sha256').read_text().splitlines())
    for name in files:
        buf=(directory/name).read_bytes().replace(b'\r\n',b'\n')
        if hashlib.sha256(buf).hexdigest()!=checks[name]:
            raise ValueError('Mismatched source '+name)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions are required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--entropy',type=Path,required=True,help='Generated fastcache files')
    parser.add_argument('--native',action='store_true',help='Build the 32-bit target and run its regression')
    parser.add_argument('--host',type=Path,nargs='+',help='1280x720 H.264 MP4 files')
    parser.add_argument('--stress',type=Path,help='ffmpeg.exe with libx264 and lavfi testsrc2')
    parser.add_argument('--frames',type=int,default=480)
    parser.add_argument('--layout',type=Path,help='Layout kit with decoder.cpp and decode.c')
    parser.add_argument('--control',type=Path,help='Generated layout control directory')
    parser.add_argument('--mode',type=int,choices=(0,1,2,3),default=1)
    parser.add_argument('--pair',type=Path,help='Also check the generated Pair macroblock code')
    args=parser.parse_args()
    host=args.host or args.stress
    if not (args.native or host):parser.error('Select --native, --host or --stress')
    if host and (not args.layout or not args.control or args.frames<1):
        parser.error('Host checks require --layout, --control and a positive frame count')
    W=args.out.resolve()
    CFG=args.entropy.resolve(strict=True)
    verify(CFG,['mvfast.h','rows.h','fastcache.c'])
    if W.exists() and any(W.iterdir()):parser.error('Output directory must be empty')
    W.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,TMP=str(W),TEMP=str(W),PYTHONDONTWRITEBYTECODE='1')
    if args.native:
        REF=require_env('FFMPEG_REF')
        TOOLS=require_env('LLVM_BIN')
        XODK=require_env('XODK_SDK')
        verify(REF/'libavcodec',['h264_mvpred.h','h264_cabac.c','h264_direct.c'])
    if host:
        HOST=require_env('FFMPEG_HOST')
        MINGW=require_env('MINGW_BIN')
        env['PATH']=str(MINGW)+os.pathsep+env['PATH']
        LAY=args.layout.resolve(strict=True)
        CONTROL=args.control.resolve(strict=True)
        clips=[p.resolve(strict=True) for p in args.host or []]
        encoder=args.stress.resolve(strict=True) if args.stress else None
        pair=args.pair.resolve(strict=True) if args.pair else None
        verify(HOST/'libavcodec',['h264_mvpred.h','h264_cabac.c','h264_direct.c'])
    os.chdir(W)
    for name in ['spatial.inc','check.c']:shutil.copyfile(HERE/name,W/name)
    generate()
    if args.native:
        target()
        i686()
    if host:
        generate_host()
        for option in ('','TRACE','AVC_STATS','AVC_STATS+AVC_SHADOW'):compile_case(option)
        if pair:compile_case('AVC_STATS',pair)
        Path('results.csv').write_text('source,frames,fast,bank_mode,file_sha256,yuv_sha256,motion_bytes,motion_sha256,shadow,skips,b_skips,interior,both,ref0,median,zero,nonzero,colzero,hits,pair\n')
        for fast in (1,0):
            for clip in clips:case(clip,args.frames,fast,args.mode,pair=bool(pair))
        if encoder:
            for clip in stress(encoder):
                for fast in (1,0):case(clip,100,fast,args.mode,pair=bool(pair))
