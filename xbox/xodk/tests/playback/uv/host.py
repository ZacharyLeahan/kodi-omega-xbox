#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Prove U/V eligibility and fallback routing on an isolated n9.1 x64 decode.
Visible pixels must match a separately recorded control in dispatch/report.
The paired kernel is a C specification here. build.py tests the Xbox body.
"""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
from build import checked, gate

HERE = Path(__file__).resolve().parent
SOURCE = "a5efabcf75e6b77ec9eb70467195ed6e7944f5651835bef95d33e6d799511ba7"
C = """
extern uint64_t pairs[2][64], total, emulated, small;

static av_noinline void uv_ref(uint8_t *u, uint8_t *v, const uint8_t *a, const uint8_t *b,
                               ptrdiff_t s, int x, int y, int avg)
{
    ++pairs[avg][x + 8*y];
    for (int plane = 0; plane < 2; ++plane) {
        uint8_t *dst = plane ? v : u;
        const uint8_t *ref = plane ? b : a;
        for (int j = 0; j < 8; ++j) {
            for (int i = 0; i < 8; ++i) {
                int pix = (ref[i]*(8-x)*(8-y) + ref[i+1]*x*(8-y) +
                           ref[s+i]*(8-x)*y + ref[s+i+1]*x*y + 32) >> 6;
                dst[i] = avg ? (dst[i]+pix+1)>>1 : pix;
            }
            dst += s;
            ref += s;
        }
    }
}
#define uv_put(...) uv_ref(__VA_ARGS__, 0)
#define uv_avg(...) uv_ref(__VA_ARGS__, 1)

"""
COUNTERS = """
    ++total;
    if (!(square && height == 16)) ++small;
    else if (emu) ++emulated;
"""


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def build(host, vlc, out):
    os.environ.update(FFMPEG_HOST=str(host), MOVIE_TEST_OUT=str(out))
    cc = runpy.run_path(str(vlc / "host.py"))["cc"]
    libs = [host / n / (n + ".a") for n in ("libavformat", "libavcodec", "libavutil")]
    source = (host / "libavcodec/h264_mb.c").read_text()
    if hashlib.sha256(source.encode()).hexdigest() != SOURCE:
        raise ValueError("Expected n9.1 h264_mb.c")
    inc = "static av_always_inline void mc_dir_part("
    where = "    if (emu) {\n        h->vdsp.emulated_edge_mc(sl->edge_emu_buffer, src_cb,"
    source = checked(source, inc, C + inc)
    source = checked(source, where, COUNTERS + gate(["put", "avg"]) + where)
    (out / "uv.c").write_text(source, newline="\n")
    exe = out / "uv.exe"
    subprocess.run([*cc, "-DBUILDING_avcodec", HERE / "host.c", out / "uv.c", *libs,
                    "-lm", "-latomic", "-lole32", "-luser32", "-lbcrypt", "-o", exe],
                   check=True, cwd=out)
    return exe


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("host", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("sources", type=Path, nargs="+", help="read-only media directory or directories")
    p.add_argument("--vlc", type=Path, default=HERE.parent / "vlc")
    p.add_argument("--dispatch", type=Path, default=HERE.parent / "dispatch")
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    exe = build(a.host.resolve(strict=True), a.vlc.resolve(strict=True), out)
    with (a.dispatch / "report/inputs.csv").open() as f:
        controls = list(csv.DictReader(f))
    measured = 0
    with (out / "host.csv").open("x", newline="") as summary, (out / "phases.csv").open("x", newline="") as detail:
        w = csv.writer(summary, lineterminator="\n")
        d = csv.writer(detail, lineterminator="\n")
        w.writerow(("label", "pictures", "pairs", "smaller", "edge16", "other", "put", "avg", "visible"))
        d.writerow(("label", "op", *(f"{i&7}{i>>3}" for i in range(64))))
        for c in controls:
            if c["codec"] != "h264":
                continue
            media = next((path / c["file"] for path in a.sources if (path / c["file"]).is_file()), None)
            if media is None:
                print("Missing", c["file"], flush=True)
                continue
            if sha(media) != c["source"]:
                raise ValueError(("Media changed", media))
            args = [exe, media.resolve(), c["packets"], str(int(c["mode"] == "fast"))]
            values = subprocess.check_output(args, cwd=out, text=True, timeout=180).strip().split(",")
            if len(values) != 133 or values[:2] != [c["pictures"], c["visible"]]:
                raise ValueError(("Decode mismatch", c["label"], values[:2]))
            total, edge, small, *bins = map(int, values[2:])
            label = c["label"]
            put, avg = sum(bins[:64]), sum(bins[64:])
            other = total - edge - small - put - avg
            if other < 0 or put == 0:
                raise ValueError(("Unexpected path count", label))
            stats = (label, c["pictures"], total, small, edge, other, put, avg, c["visible"])
            w.writerow(stats)
            print(*stats[:-1], flush=True)
            d.writerow((label, "put", *bins[:64]))
            d.writerow((label, "avg", *bins[64:]))
            measured += int(c["pictures"])
    if not measured:
        raise ValueError("No matching inputs")
    print("PASS", measured, "decoded pictures")


if __name__ == "__main__":
    main()
