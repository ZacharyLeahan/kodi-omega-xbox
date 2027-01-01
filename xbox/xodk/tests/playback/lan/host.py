# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the complete staged HTTP source against deterministic host stubs, no sockets."""
import argparse
import csv
from pathlib import Path
import os
import subprocess
import sys
from apply import install, MODES

home = Path(__file__).resolve().parent


def fixture(stage, mode, mb):
    source = stage / "xbmc/filesystem/XboxHttpFile.cpp"
    header = source.with_suffix(".h").read_text()
    text = install(source.read_text(), header, mode, mb)
    def one(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError(f"expected exactly one {old!r}")
        text = text.replace(old, new)
    one("new unsigned char[Capacity]", "allocateBody(Capacity)")
    one("std::thread worker;", "Worker worker;")
    one("std::condition_variable readable, writable;", "ObservedEvent readable{false}, writable{true};")
    one("using Clock = std::chrono::steady_clock;", "using Clock = TestClock;")
    if mode != "control":
        one("std::this_thread::sleep_for(std::chrono::milliseconds(2));",
            "batchDelay(std::chrono::milliseconds(2));")
    def strip(source):
        return "\n".join(ln for ln in source.splitlines() if not ln.startswith(("#include", "#pragma once")))
    fixture = (home / "mock.cpp.in").read_text() + "\n" + (home / "checks.cpp.in").read_text()
    fixture = fixture.replace("@HTTP_HEADER@", strip(header)).replace("@HTTP_SOURCE@", strip(text))
    fixture = fixture.replace("@VARIANT@", str(("control", *MODES).index(mode))).replace("@MAX_MIB@", str(mb))
    return fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--compiler", default="g++")
    parser.add_argument("--mib", nargs="+", type=int, choices=(2,12,20), default=[2,12,20])
    parser.add_argument("--modes", nargs="+", choices=("control", *MODES), default=["control", *MODES])
    parser.add_argument("--repeat", type=int, default=1)
    opts = parser.parse_args()
    out = opts.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    os.environ.update(TMP=str(out), TEMP=str(out), TMPDIR=str(out))
    with (out / "model.csv").open("w",newline="") as f:
        writer = csv.writer(f)
        writer.writerow("mode mib interval_us elapsed_us recv_calls poll_calls batch_delays cv_notify".split())
        for mode in opts.modes:
            for mb in opts.mib:
                name = f"{mode}{mb}"
                cpp = out / (name + ".cpp")
                exe = out / (name + (".exe" if os.name == "nt" else ""))
                cpp.write_text(fixture(opts.stage.resolve(),mode,mb),encoding="utf-8")
                print("Building",name,flush=True)
                subprocess.run([opts.compiler,"-std=c++17","-pthread","-O2","-Wall","-Wextra",cpp,"-o",exe],
                               cwd=out,check=True)
                for i in range(opts.repeat):
                    p = subprocess.run([exe], cwd=out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       timeout=30, text=True, errors="replace")
                    print(p.stdout, end="",flush=True)
                    (out / f"{name}-{i}.log").write_text(p.stdout)
                    p.check_returncode()
                    if "PASS all mocked checks" not in p.stdout:
                        raise ValueError("missing completion message")
                    for ln in p.stdout.splitlines():
                        if ln.startswith("MODEL "):
                            writer.writerow([mode,*ln.split()[2:]])
                    f.flush()


if __name__ == "__main__":
    main()
