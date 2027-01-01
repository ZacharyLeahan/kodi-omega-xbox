# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the actual staged retirement policy and n9.1 AVBuffer implementation under mock GL."""
import argparse, os, shutil, subprocess
from pathlib import Path
from stage import patch, section
kit=Path(__file__).resolve().parent

def body(t,left,right):
    begin=t.index(left)
    return t[begin:t.index(right,begin)]

def generate(folder,ring,sdk,retiring):
    core=folder/'xbmc/cores'
    cpp=(core/'XboxMP4.cpp').read_text()
    header=(core/'XboxPlanarVideo.h').read_text()
    mock=(ring/'host.cpp').read_text()
    binder=(ring/'bind.cpp').read_text()
    gl=sdk/'engines/opengl'
    gpu=sdk/'graphics/gpu'
    def glsrc(path):
        return (gl/path).read_text(encoding='utf-8')
    def function(t,signature):
        n=t.index(signature)
        return t[n:t.index('\n}',n)+2]
    f=glsrc('texture/images.cpp')
    fb=glsrc('framebuffer/framebuffers.cpp')
    manager=glsrc('state/resources.cpp')
    fences=(gpu/'fences.cpp').read_text(encoding='utf-8')
    # These are the actual SDK routines. Host-only stubs provide the context,
    # object registry, push buffer and observed semaphore. No GPU waits.
    methods=[
        body(manager,'void MarkUsed(','void WaitUntilUnused('),
        function(manager,'void ForgetUse('),
        function(manager,'void FreeAfterUse('),
        function(glsrc('texture/stages.cpp'),'void MarkTexturesUsed('),
        function(glsrc('texture/back_buffer_texture.cpp'),'void ForgetBackBufferTexture('),
        function(glsrc('texture/textures.h'),'inline void TextureImagesChanged('),
        function(fb,'bool HoldsTexture('),function(fb,'void TextureStorageChanged('),
        function(f,'void MarkTexturesDirty('),function(f,'void FreeTexture(')]
    driver=[
        function((gpu/'start_and_stop.cpp').read_text(encoding='utf-8'),'bool IsAcquired('),
        function(fences,'uint32_t PassedFence()'),function(fences,'uint32_t InsertFence()'),
        function(fences,'bool HasPassed(')]
    # Confirm the source path that populates stageTextures on immediate draws.
    assert 'EndPrimitive(*context);' in glsrc('api/vertices.cpp')
    imm=glsrc('geometry/immediate.cpp')
    assert 'Draw(context, batch.mode,' in function(imm,'void EndPrimitive(')
    emit=function(imm,'void DrawUnmeasured(')
    assert emit.index('WriteDirtyState(context, push);') < emit.index('MarkTexturesUsed(context);') < emit.index('gpu::EndPushBatched(push);')
    assert 'context.objects.stageTextures[stage] = sampled ? sampled->texture : nullptr;' in glsrc('emit/emit_textures.cpp')
    assert 'static_cast<void>(FenceUses(*context));' in glsrc('state/context.cpp')
    retire=(kit/'retire.cpp').read_text()
    binder=binder[binder.index('extern "C" uint32_t XboxVideoFence()'):]
    asm='__asm__ __volatile__("sfence\\n\\twbinvd" ::: "memory");'
    assert binder.count(asm)==1
    binder=binder.replace(asm,'++flushes;')
    assert 'wbinvd' not in binder
    surface=body(cpp,'struct XboxSurfaceLayout','void CXboxMP4::ReleasePlanarTextures')
    values={'BUFFER_STUB':mock[:mock.index('#include "surface.inc"')],
            'SURFACE':surface,'BINDER':binder,
            'FREE':'\n'.join(methods),'DRIVER':'\n'.join(driver),
            'ADAPTER':retire[retire.index('extern "C" bool XboxRetireVideoPlanes'):],
            'PICTURE':body(header,'struct XboxPlanarPicture','// Three single-channel'),
            'RING':body((core/'XboxMP4.h').read_text(),'struct XboxVideoRing','#endif'),
            'METHOD':body(header,'  bool Retire(','  void Release()') if retiring else '',
            'CORE':section(cpp),'RETIRING':str(retiring).lower()}
    t=(kit/'host.cpp.in').read_text()
    for k,v in values.items():
        assert t.count('@'+k+'@')==1
        t=t.replace('@'+k+'@',v)
    return t

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('stage','ring','source','ffmpeg','out'):
        p.add_argument('--'+arg,required=True,type=Path)
    a=p.parse_args()
    out=a.out.resolve()
    if not __debug__: p.error("keep Python assertions enabled")
    out.mkdir(parents=True,exist_ok=False)
    assert not out.is_relative_to(a.stage.resolve())
    os.environ.update(TMP=str(out),TEMP=str(out),TMPDIR=str(out))
    ff=a.ffmpeg.resolve()
    def run(*cmd):
        subprocess.run(cmd,cwd=out,check=True,timeout=60)
    run('gcc','-std=gnu11','-I',ff,'-I',ff/'compat/stdbit','-DHAVE_AV_CONFIG_H','-O2','-c',ff/'libavutil/buffer.c','-o','buffer.o')
    for mode in ('retire','control'):
        root=out/mode
        # Generate an isolated four-file fixture even for a full Omega tree.
        for rel in ("Audit.h", "xbmc/cores/XboxMP4.cpp", "xbmc/cores/XboxMP4.h",
                    "xbmc/cores/XboxPlanarVideo.h"):
            dst = root / rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(a.stage / rel, dst)
        patch(root,mode=='retire',True)
        t=generate(root,a.ring,a.source,mode=='retire')
        src=out/(mode+'.cpp')
        src.write_text(t)
        exe=out/(mode+'.exe' if os.name=='nt' else 'test-'+mode)
        run('g++','-std=c++20','-O2','-pthread','-I',ff,src,'buffer.o','-o',exe)
        run(exe)

if __name__=='__main__':main()
