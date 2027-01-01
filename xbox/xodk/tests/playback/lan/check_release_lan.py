# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline regression checks for the ordinary XODK Release LAN path."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[3] / "port"
# LLVM 21.1.8 -dr, excluding file headers. Includes COFF code relocations.
BATCH = "befa703aada31f2b6e1224466b37cfc6f3952e920c033badce86c320f646a226"
HINT = "15348f1d867ea5e3e212db78b0226475df8dc19c3835296ce4bbed0ec074a823"
SYNC = r"""
int main()
{
  std::mt19937 rng(399);
  for (auto& b : content)
    b = static_cast<unsigned char>(rng());
  auto& m = reset();
  File f;
  CURL url;
  std::string type;
  assert(File::ProbeContentType(url,type) && type=="video/mp4");
  assert(f.Exists(url));
  HostStat stat{};
  assert(f.Stat(url,&stat)==0 && stat.st_size == m.length);
  m.headersBody = 87;
  assert(f.Open(url) && f.GetPosition()==0);
  assert(checkRead(f,4096)==87 && checkRead(f,4096)==4096);
  auto old = f.GetPosition();
  assert(f.Seek(-1,SEEK_SET)<0 && f.GetPosition()==old);
  assert(f.Seek(111,SEEK_CUR)==old+111 && !m.opened);
  assert(checkRead(f,1024)==87 && m.ranges.back()==old+111);
  m.badRange = true;
  assert(f.Seek(0,SEEK_SET)==0 && f.Read(output.data(),17)<0 && !m.opened);
  m.badRange = false;
  assert(checkRead(f,1024)==87 && m.ranges.back()==0);
  assert(f.Seek(-13,SEEK_END)==m.length-13);
  assert(checkRead(f,1024)==13 && f.Read(output.data(),64)==0);
  f.Close();
  f.Close();
  assert(m.timeout==8000 && !m.allocated && !m.launches && !m.active && !m.polls && !m.opened);
  std::cout << "PASS synchronous recv, seeks, header bytes, failed range, probes, EOF\n";
}
"""


def fixture(source, fixtures, optimized):
    cpp = (source / "xbmc/filesystem/XboxHttpFile.cpp").read_text(encoding="utf-8")
    header = (source / "xbmc/filesystem/XboxHttpFile.h").read_text(encoding="utf-8")
    if optimized:
        for old, new in (
            ("new unsigned char[Capacity]", "allocateBody(Capacity)"),
            ("std::thread worker;", "Worker worker;"),
            ("std::condition_variable readable, writable;", "ObservedEvent readable{false}, writable{true};"),
            ("using Clock = std::chrono::steady_clock;", "using Clock = TestClock;"),
            ("std::this_thread::sleep_for(std::chrono::milliseconds(2));", "batchDelay(std::chrono::milliseconds(2));"),
        ):
            if cpp.count(old) != 1:
                raise ValueError("Review the mock injection for " + old)
            cpp = cpp.replace(old, new)

    def body(text):
        return "\n".join(ln for ln in text.splitlines() if not ln.startswith(("#include", "#pragma once")))

    mock = (fixtures / "mock.cpp.in").read_text(encoding="utf-8")
    checks = (fixtures / "checks.cpp.in").read_text(encoding="utf-8")
    if not optimized:
        checks = checks[:checks.index("void shortReads()")] + SYNC
    mock = mock.replace("@HTTP_HEADER@", body(header)).replace("@HTTP_SOURCE@", body(cpp))
    return mock.replace("@VARIANT@", "2" if optimized else "0").replace("@MAX_MIB@", "2") + "\n" + checks


def host(source, fixtures, output, compiler):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, TEMP=str(output), TMP=str(output), TMPDIR=str(output))
    for opt in (False, True):
        name = "batch2" if opt else "sync"
        exe = output / (name + (".exe" if os.name == "nt" else ""))
        cpp = output / (name + ".cpp")
        cpp.write_text(fixture(source, fixtures, opt), encoding="utf-8")
        cmd = [compiler, "-std=c++17", "-pthread", "-O2", "-Wall", "-Wextra"]
        if opt:
            cmd.append("-DKODI_XODK_LAN_BATCH=1")
        subprocess.run([*cmd, cpp, "-o", exe], check=True, cwd=output, env=env, timeout=90)
        subprocess.run([exe], cwd=output, env=env, check=True, timeout=45)


def verify_object(objdump, obj, expected):
    out = subprocess.check_output([objdump, "-dr", obj], timeout=30).replace(b"\r\n", b"\n")
    h = hashlib.sha256(out[out.index(b"Disassembly of section"):]).hexdigest()
    if h != expected:
        raise ValueError(f"Review {obj.name} instructions and relocations, got {h}, expected {expected}")
    print("PASS", obj.name, h)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_subparsers(dest="command", required=True)
    test = group.add_parser("host")
    test.add_argument("out", type=Path, help="fresh scratch folder")
    test.add_argument("--compiler", default="g++")
    test.add_argument("--source", type=Path, default=PORT, help="port or staged source root")
    test.add_argument("--fixtures", type=Path, default=HERE)
    compare = group.add_parser("objects")
    compare.add_argument("http", type=Path, help="Release XboxHttpFile.cpp.obj")
    compare.add_argument("checksum", type=Path, help="Release inet_chksum.c.obj")
    compare.add_argument("--objdump", default="llvm-objdump")
    args = parser.parse_args()
    if args.command == "host":
        host(args.source, args.fixtures, args.out, args.compiler)
    else:
        verify_object(args.objdump, args.http, BATCH)
        verify_object(args.objdump, args.checksum, HINT)


if __name__ == "__main__":
    main()
