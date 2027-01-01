# SPDX-License-Identifier: GPL-2.0-or-later
"""Stage an isolated XODK HTTP worker experiment in a disposable uSmooth tree."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

BASE = "3eb78791ccbddc3d0fa073968cb7f220943ea590f6e2e80ea3d248daab150d24"
HEADER = "7a6c4227499c633cb32e775e5f24c0d8bda7b830b9e2a195796a175d0741e2a8"
MODES = ("drain", "batch", "spare", "pulse")
CAPACITY = "  static constexpr size_t Capacity = 2048 * 1024;"
INIT = "    : worker([this, fd, remaining] {"


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def install(text, header, mode, mb=2):
    if digest(text) != BASE or digest(header) != HEADER:
        raise ValueError("requires unmodified uSmooth HTTP .cpp and read-ahead .h, before netbuf.py")
    if mode not in (*MODES, "control") or mb not in (2, 12, 20):
        raise ValueError("unsupported worker or memory setting")
    if mode != "control":
        body = Path(__file__).with_name("receive.inc").read_text()
        body = body.replace("@COALESCE@", str(mode != "drain").lower())
        body = body.replace("@BACKGROUND@", str(mode == "spare").lower())
        text = text[:text.index("  void Receive(")] + body.rstrip() + "\n\n" + text[text.index("  bool Skip("):]
        text = text.replace("  bool stop{}, done{};", "  bool stop{}, done{}, waiting{};")
        text = text.replace("XODK_RUNTIME_THREAD_PRIORITY_ABOVE_NORMAL", "XODK_RUNTIME_THREAD_PRIORITY_NORMAL")
    if mode == "pulse":
        policy = Path(__file__).with_name("pressure.inc").read_text().rstrip()
        text = text.replace("#include <xodk/runtime/memory.h>",
                            "#include <xodk/console/system.hpp>\n#include <xodk/runtime/memory.h>")
        text = text.replace("  std::thread worker;", policy + "\n  std::thread worker;")
        text = text.replace("if (Capacity - used < Chunk)", "if (Capacity - used < Chunk || !AllowFetch())")
        text = text.replace("return stop || Capacity - used >= Resume;",
                            "return stop || (Capacity - used >= Resume && AllowFetch());")
        text = text.replace("waiting && Capacity - used >= Resume", "waiting && Capacity - used >= Resume && AllowFetch()")
        text = text.replace("    used -= bytes;", "    used -= bytes;\n    UpdateLoad();")
        text = text.replace("      const size_t length = std::min<int64_t>(std::min(Chunk, Capacity - tail), remaining);",
                            """      const size_t room = limited && !urgent ? std::min(credit, Chunk) : Chunk;
      const size_t length = std::min<int64_t>(std::min(room, Capacity - tail), remaining);""")
        text = text.replace("      remaining -= n;", """      remaining -= n;
      if (used >= 768 * 1024)
        urgent = false;
      credit -= std::min(credit, static_cast<size_t>(n));""")
        assert text.count("AllowFetch()") == 4 and "std::min(credit, Chunk)" in text
    if mb != 2:
        # Same condition and fallback as the isolated Netbuf and NetbufHuge builds.
        text = text.replace(CAPACITY, "  const size_t Capacity;")
        text = text.replace(INIT, f"""    : Capacity(remaining > 64 * 1024 * 1024 &&
               xodk_runtime_get_available_memory_bytes() > {mb + 13}u * 1024 * 1024
                 ? {mb}u * 1024 * 1024 : 2u * 1024 * 1024),
      worker([this, fd, remaining] {{""")
    return text


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("stage", type=Path, help="disposable uSmooth tree")
    p.add_argument("mode", choices=MODES)
    p.add_argument("--mib", type=int, choices=(2, 12, 20), default=2,
                   help="use 2 before a separate netbuf.py invocation")
    args = p.parse_args()
    path = args.stage / "xbmc/filesystem/XboxHttpFile.cpp"
    header = path.with_suffix(".h")
    source = install(path.read_text(), header.read_text(), args.mode, args.mib)
    path.write_text(source, encoding="utf-8", newline="\n")
    print(path.name, args.mode, args.mib, "MiB", digest(source))


if __name__ == "__main__":
    main()
