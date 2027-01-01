# SPDX-License-Identifier: GPL-2.0-or-later
"""FFmpeg n9.1 dispatch slots in ABI order. Match this to the selected target headers."""
from itertools import product

CONTEXTS = {
    "h264qpel": ("H264QpelContext", "h264qpel", "ff_h264qpel_init"),
    "h264chroma": ("H264ChromaContext", "h264chroma", "ff_h264chroma_init"),
    "h264dsp": ("H264DSPContext", "h264dsp", "ff_h264dsp_init"),
    "h264pred": ("H264PredContext", "hpc", "ff_h264_pred_init"),
    "videodsp": ("VideoDSPContext", "vdsp", "ff_videodsp_init"),
    "hpeldsp": ("HpelDSPContext", "", "ff_hpeldsp_init"),
    "qpeldsp": ("QpelDSPContext", "", "ff_qpeldsp_init"),
    "idctdsp": ("IDCTDSPContext", "", "ff_idctdsp_init"),
    "blockdsp": ("BlockDSPContext", "", "ff_blockdsp_init"),
    "h263dsp": ("H263DSPContext", "", "ff_h263dsp_init"),
    "mpeg4videodsp": ("Mpeg4VideoDSPContext", "", "ff_mpeg4videodsp_init"),
}


def fields(group):
    if group == "h264qpel":
        for op, width, phase in product(("put", "avg"), (16, 8, 4), range(16)):
            i = (16, 8, 4).index(width)
            yield f"{op}_h264_qpel_pixels_tab[{i}][{phase}]", op, width, phase % 4, phase // 4
    elif group == "h264chroma":
        for op, i in product(("put", "avg"), range(4)):
            yield f"{op}_h264_chroma_pixels_tab[{i}]", op, 8 >> i, "", ""
    elif group == "h264dsp":
        for op, i in product(("weight", "biweight"), range(4)):
            yield f"{op}_pixels_tab[{i}]", op, 16 >> i, "", ""
        names = []
        for plane in ("luma", "chroma"):
            for kind in ("", "_intra"):
                names.extend(["v_loop_filter_" + plane + kind, "h_loop_filter_" + plane + kind,
                              "h_loop_filter_" + plane + "_mbaff" + kind])
        names.extend(("loop_filter_strength idct_add idct8_add idct_dc_add idct8_dc_add idct_add16 "
                      "idct8_add4 idct_add8 idct_add16intra luma_dc_dequant_idct chroma_dc_dequant_idct "
                      "add_pixels8_clear add_pixels4_clear startcode_find_candidate").split())
        for name in names:
            yield name, "", "", "", ""
    elif group == "h264pred":
        for table, count in (("4x4", 15), ("8x8l", 12), ("8x8", 11), ("16x16", 9),
                             ("4x4_add", 2), ("8x8l_add", 2), ("8x8l_filter_add", 2),
                             ("8x8_add", 3), ("16x16_add", 3)):
            for i in range(count):
                yield f"pred{table}[{i}]", table, int(table.split("x")[0]), "", ""
    elif group in ("hpeldsp", "qpeldsp"):
        scale, rows = (2, 4) if group == "hpeldsp" else (4, 2)
        middle = "" if group == "hpeldsp" else "qpel_"
        for op in ("put", "avg", "put_no_rnd"):
            for i in range(rows - int(op == "put_no_rnd" and scale == 2)):
                for p in range(scale * scale):
                    name = f"{op}_{middle}pixels_tab[{i}][{p}]"
                    yield name, op, 16 >> i, p % scale, p // scale
        if scale == 2:
            for p in range(4):
                yield f"avg_no_rnd_pixels_tab[{p}]", "avg_no_rnd", 16, p % 2, p // 2
    else:
        names = {"videodsp": "emulated_edge_mc prefetch",
                 "idctdsp": "put_pixels_clamped put_signed_pixels_clamped add_pixels_clamped idct idct_put idct_add",
                 "blockdsp": "clear_block clear_blocks fill_block_tab[0] fill_block_tab[1]",
                 "h263dsp": "h263_h_loop_filter h263_v_loop_filter",
                 "mpeg4videodsp": "gmc1 gmc"}
        for name in names[group].split():
            yield name, "", "", "", ""


def slots(groups=CONTEXTS):
    for group in groups:
        for index, (member, op, width, x, y) in enumerate(fields(group)):
            yield dict(group=group, member=member, offset=index*4, op=op, width=width, x=x, y=y)
