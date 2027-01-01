# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the opt-in 1408-byte-pitch early motion prefetch experiment."""
from pathlib import Path
import argparse, csv, hashlib, os, shutil, struct, subprocess

HERE = Path(__file__).resolve().parent


def run(*args, code=False):
    if args[0] in ('gcc', 'g++'):
        args = (MINGW / (args[0] + '.exe'), *args[1:])
    r = subprocess.run(args, cwd=W, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
                       text=True, errors='replace')
    if code:
        return r.returncode
    if r.returncode:
        raise RuntimeError(f'{args[0]} returned {r.returncode}\n{r.stderr[:2400]}')
    return r.stdout


def rep(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Expected one occurrence of ' + old[:70])
    return text.replace(old, new)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def generate():
    for name in ('early.h','early.c','choose.S'):
        if HERE != W:
            shutil.copyfile(HERE / name, W / name)
    shutil.copyfile(CFG / 'rows.h', W / 'rows.h')
    for source, dest in ((CFG / 'mvfast.h', 'mvfast.h'), (REF / 'libavcodec/h264_mvpred.h', 'mvbase.h')):
        s=rep(source.read_text(), '#include "h264dec.h"', '#include "h264dec.h"\n#include "early.h"')
        key='    write_back_motion(h, sl, mb_type);'
        s=rep(s, key, '    XB_SKIP(h, sl, mb_type);\n' + key)
        (W/dest).write_text(s, newline='\n')
    def cabac(text):
        key='        write_back_motion(h, sl, mb_type);'
        return rep(text, key, '        XB_INTER(h, sl, mb_type);\n'+key)
    (W/'entropy.c').write_text(cabac((CFG/'fastcache.c').read_text()),newline='\n')
    host=rep((REF/'libavcodec/h264_cabac.c').read_text(),'#include "h264_mvpred.h"',
             '#include "rows.h"\n#include "mvfast.h"')
    (W/'host_entropy.c').write_text(cabac(host),newline='\n')
    cavlc=rep((REF/'libavcodec/h264_cavlc.c').read_text(),'#include "h264_mvpred.h"','#include "mvbase.h"')
    cavlc=rep(cavlc,'''    if(IS_INTER(mb_type))
        write_back_motion(h, sl, mb_type);''','''    if(IS_INTER(mb_type)) {
        XB_INTER(h, sl, mb_type);
        write_back_motion(h, sl, mb_type);
    }''')
    (W/'cavlc.c').write_text(cavlc,newline='\n')
    mb=(MB/'h264_mb.c').read_text()
    start=mb.index('\n{',mb.index('static av_always_inline void prefetch_motion'))+2
    end=mb.index('\n}',start)
    (W/'quiet.c').write_text(mb[:start]+'\n    return;'+mb[end:],newline='\n')
    (W/'host_mb.c').write_text(mb[:start]+'''
    extern unsigned p3_mask, p3_selected;
    if (p3_mask==1) p3_selected=1;
    if (p3_mask>0 && p3_mask<5) return;
'''+mb[start:],newline='\n')
    shutil.copyfile(MB/'h264_mb_template.c',W/'h264_mb_template.c')


def native_flags():
    args='--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc -DXODK=1 -D_XBOX=1 -D_ISOC11_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE -D_XOPEN_SOURCE=600 -std=c17 -U__STRICT_ANSI__ -fomit-frame-pointer -O3 -fno-math-errno -fno-signed-zeros -mstack-alignment=16 -gline-tables-only -DHAVE_AV_CONFIG_H -DBUILDING_avcodec'.split()
    for d in ('include','include/stdlib','include/stdlib/c'):
        args+=['-isystem',XODK/d]
    return args+['-I',REF,'-I',REF/'libavcodec','-I',REF/'compat/stdbit']


def text_section(p):
    data=Path(p).read_bytes()
    machine, count=struct.unpack_from('<HH',data)
    assert machine==0x14c
    for i in range(count):
        key,n,a=struct.unpack_from('<8s8xII',data,20+i*40)
        if key.rstrip(b'\0')==b'.text':
            return data[a:a+n]
    raise ValueError('Missing .text')


def exports(p):
    return {x for x in run(TOOLS/'llvm-nm.exe','-g','--defined-only','--format=just-symbols',p).splitlines()
            if not x.startswith('.refptr.')}


def target():
    files=[]
    for name in ('early','entropy','cavlc','quiet'):
        extra=['-mno-stackrealign'] if name=='entropy' else []
        run(TOOLS/'clang.exe',*native_flags(),*extra,'-c',name+'.c','-o',name+'.o')
        if name!='quiet':
            files.append(W/(name+'.o'))
    assert exports('entropy.o')==exports(CFG/'fastcache.o')
    assert exports('cavlc.o')==exports(REF/'libavcodec/h264_cavlc.o')
    for name,path in [('old',CACHE), ('quiet',W/'quiet.o')]:
        key='_ff_h264_hl_decode_mb'
        assert exports(path)=={key}
        dest=W/(name+'_mb.o')
        run(TOOLS/'llvm-objcopy.exe','--redefine-sym',key+'=_'+name+key,path,dest)
        assert text_section(path)==text_section(dest)
        files.append(dest)
    run(TOOLS/'clang.exe','--target=i686-pc-windows-gnu','-march=pentium3','-c','choose.S','-o','choose.o')
    files.append(W/'choose.o')
    (W/'objects.rsp').write_text(''.join(f'"{p.as_posix()}"\n' for p in files))
    with (W/'code.csv').open('w',newline='') as f:
        table=csv.writer(f,lineterminator='\n')
        table.writerow(['object','text_bytes','text_sha256','object_sha256'])
        for p in files:
            code=text_section(p)
            table.writerow([p.name,len(code),hashlib.sha256(code).hexdigest(),sha(p)])
            print(p.name,len(code),exports(p),flush=True)
    (W/'early.asm').write_text(run(TOOLS/'llvm-objdump.exe','-dr','--x86-asm-syntax=intel','early.o'))
    (W/'choose.asm').write_text(run(TOOLS/'llvm-objdump.exe','-dr','--x86-asm-syntax=intel','choose.o'))


def compare_build():
    harness=(LAY/'decode.c').read_text()
    harness=rep(harness,'    c->opaque=&t;', '''    if(getenv("FAST_MODE")) {
        c->skip_loop_filter=AVDISCARD_ALL;
        c->flags2|=AV_CODEC_FLAG2_FAST;
    }
    c->opaque=&t;''')
    harness=rep(harness,'int main(int argc,char **argv){','''unsigned p3_mask, p3_selected;
int main(int argc,char **argv){''')
    harness=harness[:harness.index('    decode(argv[1],count,0,')]+'''    p3_mask=atoi(argv[3]);
    decode(argv[1],count,atoi(argv[4]),NULL,result);
#ifdef EARLY_STATS
    extern unsigned long long xb_stats[16];
    printf("%u,",p3_selected);
    for(int i=0;i<9;i++)printf("%llu,",xb_stats[i]);
    puts("");
#endif
    return 0;
}
'''
    Path('host.c').write_text(harness)
    for name in ('stock','variant'):
        extra=[]
        flags=['gcc','-std=gnu17','-O3','-DPIC','-DHAVE_AV_CONFIG_H','-DBUILDING_avcodec','-I',HOST,
               '-I',HOST/'libavcodec','-I',HOST/'compat/stdbit']
        if name=='variant':
            flags.append('-DEARLY_STATS')
            for code in ('early','host_entropy','cavlc','host_mb'):
                obj='host-'+code+'.o'
                run(*flags,'-c',code+'.c','-o',obj)
                extra.append(obj)
        run('gcc','-std=gnu17','-O3','-I',HOST,*(['-DEARLY_STATS'] if extra else []),
            '-c','host.c','-o',name+'.o')
        run('g++','-std=c++17','-O2','-I',HOST,'-I',CONTROL/'obj/hoststub','-I',CONTROL,
            LAY/'decoder.cpp',name+'.o',*extra,HOST/'libavformat/libavformat.a',
            HOST/'libavcodec/libavcodec.a',HOST/'libavutil/libavutil.a','-lm','-latomic',
            '-lole32','-luser32','-lbcrypt','-o',name+'.exe')


def validate():
    if HERE != W:
        shutil.copyfile(HERE/'check.c',W/'check.c')
    flags=[*native_flags(),'-mno-stack-arg-probe','-ffreestanding','-fno-builtin']
    run(TOOLS/'clang.exe',*flags,'-DEARLY_AUDIT','-Dxb_early=audited','-c','early.c','-o','audit.o')
    run(TOOLS/'clang.exe',*flags,'-c','check.c','-o','check.o')
    run(TOOLS/'lld-link.exe','/machine:x86','/nodefaultlib','/entry:entry','/safeseh:no',
        '/subsystem:console','/out:check.exe','check.o','choose.o','early.o','audit.o')
    status=run(W/'check.exe',code=True)
    if not 0x100000<status<0x110000:
        raise ValueError('i686 failed: '+str(status))
    print('i686 tests 65536, with prefetch addresses',status-0x100000,flush=True)


def checks(clips,count,fast,mode):
    if fast:env['FAST_MODE']='1'
    else:env.pop('FAST_MODE',None)
    results=Path('results.csv')
    new=not results.exists()
    with results.open('a',newline='') as f:
        table=csv.writer(f,lineterminator='\n')
        if new:
            table.writerow('fixture frames fast geometry mode file_sha256 yuv_sha256 selected calls lists list0 list1 usable edges hints omitted crossing'.split())
        for clip in clips:
            file_hash=sha(clip)
            stock=run(W/'stock.exe',clip,str(count),'0',str(mode)).splitlines()[0].split(',')[-1]
            assert len(stock)==64
            for policy in range(6):
                raw=run(W/'variant.exe',clip,str(count),str(policy),str(mode)).splitlines()
                sig=raw[0].split(',')[-1]
                assert sig==stock,(clip,policy)
                values=list(map(int,raw[1].strip(',').split(',')))
                print(clip.stem,count,fast,mode,policy,values,flush=True)
                assert len(values)==10
                if mode==1:
                    assert values[0]==policy, values
                if policy==3:full=values
                if policy==4:
                    assert full[1:7]==values[1:7] and full[7]==values[7]+values[8]
                table.writerow([clip.stem,count,int(fast),mode,policy,file_hash,sig,*values])
                f.flush()


def directory(key):
    return Path(os.environ[key]).resolve(strict=True)


def verify(folder,names):
    checks={line.split()[1]:line.split()[0] for line in (HERE/'sources.sha256').read_text().splitlines()}
    for name in names:
        data=(folder/name).read_bytes().replace(b'\r\n',b'\n')
        if hashlib.sha256(data).hexdigest()!=checks[name]:
            raise ValueError('Source mismatch '+name)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions are required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--entropy',required=True,type=Path,help='Generated fastcache folder')
    parser.add_argument('--prefetch',required=True,type=Path,help='Generated prefetch source directory')
    parser.add_argument('--native',type=Path,help='Build Xbox objects with the existing cache.o as control')
    parser.add_argument('--layout',type=Path)
    parser.add_argument('--control',type=Path)
    parser.add_argument('--host',type=Path,nargs='+')
    parser.add_argument('--frames',type=int,default=480)
    parser.add_argument('--short',type=Path,nargs='+',help='Additional 100-frame clips')
    parser.add_argument('--model',action='store_true',help='Simulate the first 96 frames of each main clip')
    args=parser.parse_args()
    if not (args.native or args.host):parser.error('Select --native or --host')
    if args.host and not (args.control and args.layout):parser.error('Supply --layout and --control')
    W=args.out.resolve()
    if W.exists() and any(W.iterdir()):parser.error('Select a fresh output directory')
    W.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,TMP=str(W),TEMP=str(W),PYTHONDONTWRITEBYTECODE='1')
    REF=directory('FFMPEG_REF')
    CFG=args.entropy.resolve(strict=True)
    MB=args.prefetch.resolve(strict=True)
    verify(REF/'libavcodec',['h264_cabac.c','h264_cavlc.c','h264_mvpred.h'])
    verify(CFG,['mvfast.h','rows.h','fastcache.c'])
    verify(MB,['h264_mb.c','h264_mb_template.c'])
    if args.native:
        XODK=directory('XODK_SDK')
        TOOLS=directory('LLVM_BIN')
        CACHE=args.native.resolve(strict=True)
        if hashlib.sha256(text_section(CACHE)).hexdigest()!='569f9ba8b9db7f57a108b9c189339871e200ad5f12c3295e4185913bacf0753d':
            raise ValueError('Unexpected cache.o code')
    if args.host:
        HOST=directory('FFMPEG_HOST')
        MINGW=directory('MINGW_BIN')
        env['PATH']=str(MINGW)+os.pathsep+env['PATH']
        LAY=args.layout.resolve(strict=True)
        CONTROL=args.control.resolve(strict=True)
        clips=[f.resolve(strict=True) for f in args.host]
        short=[f.resolve(strict=True) for f in args.short or []]
        verify(HOST/'libavcodec',['h264_cabac.c','h264_cavlc.c','h264_mvpred.h'])
    os.chdir(W)
    generate()
    if args.native:
        target()
        validate()
    if args.host:
        compare_build()
        for fast in (True,False):
            checks(clips,args.frames,fast,1)
            if short:checks(short,100,fast,1)
        if args.model:
            import sys
            sys.modules['make']=sys.modules[__name__]
            import model
            model.build()
            model.simulate(clips,96)
