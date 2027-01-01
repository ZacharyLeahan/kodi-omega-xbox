# SPDX-License-Identifier: LGPL-2.1-or-later
# Isolated FFmpeg n9.1 H264 weighting dispatch trial for the Pentium III.
import shutil
from configure import base, compile, llvm, root, sp

output = base / "weighted"


def emit():
    source = root / "libavcodec"
    text = (source / "h264dsp_template.c").read_text()
    if "xbox_" in text:
        raise ValueError("Use an unmodified FFmpeg n9.1 tree")
    key = '#include "bit_depth_template.c"'
    assert text.count(key) == 1
    text = text.replace(key, '#include "xbox_weight.h"\n' + key)
    for pos, body in [
        (
            'int log2_denom, int weight, int offset)',
            r'''    if (BIT_DEPTH == 8 && W >= 8 && height > 0 && (unsigned)log2_denom <= 7 && \
        (unsigned)weight + 128u <= 256u && (unsigned)offset + 128u <= 255u) { \
        xbox_uni(_block, stride, W, height, log2_denom, weight, offset); \
        return; \
    } \
''',
        ),
        (
            'int log2_denom, int weightd, int weights, int offset)',
            r'''    if (BIT_DEPTH == 8 && W >= 8 && height > 0 && (unsigned)log2_denom <= 7 && \
        (unsigned)weightd + 128u <= 256u && (unsigned)weights + 128u <= 256u && \
        (unsigned)offset + 256u <= 512u) { \
        xbox_bi(_dst, _src, stride, W, height, log2_denom, weightd, weights, offset); \
        return; \
    } \
''',
        ),
    ]:
        assert text.count(pos) == 1
        index = text.index("    int y;", text.index(pos))
        text = text[:index] + body + text[index:]

    output.mkdir(exist_ok=True)
    shutil.copyfile("xbox_weight.h", output / "xbox_weight.h")
    (output / "h264dsp_template.c").write_text(text, newline="\n")
    shutil.copyfile(source / "h264dsp.c", output / "h264dsp.c")
    compile(output / "h264dsp.c", output / "h264dsp.o")


def validate():
    compile(root / "libavcodec/h264dsp.c", output / "reference.obj",
            ["-Dff_h264dsp_init=ref_init", "-Dff_h264dsp_init_x86=no_dsp"])
    compile(root / "libavcodec/h264idct.c", output / "ref_idct.obj")
    compile("validate_weight.c", output / "test.obj",
            ["-fno-builtin", "-fno-strict-aliasing"])
    objs = [output / name for name in
            ("test.obj", "reference.obj", "ref_idct.obj", "h264dsp.o")]
    objs += ["dsp.o", "h264_deblock.o", "h264_idct.o", "legacy.o",
             "h264_qpel_8bit.o", "h264_chromamc.o", "fpel.o"]
    exe = output / "check.exe"
    sp.run([llvm / "lld-link.exe", "/out:" + str(exe), "/entry:entry",
            "/nodefaultlib", "/machine:x86", "/subsystem:console",
            "/safeseh:no", *objs], check=True)
    result = sp.run([exe])
    if result.returncode != 19:
        raise RuntimeError(f"H.264 weighting mismatch or crash {result.returncode}")
    print("PASS 98,304 block comparisons across 8/9/10/12/14 bits "
          "and 12,648,448 exact implicit sample pairs")


if __name__ == "__main__":
    emit()
    validate()
