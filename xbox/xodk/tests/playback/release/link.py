# SPDX-License-Identifier: GPL-2.0-or-later
"""Fresh CMake/Ninja integration. Reuse source paths only, never existing object lists."""
from pathlib import Path
import re
import shutil

from kernels import source, run, py

DEPS = "CJSON_SOURCE CROSSGUID FMT FREETYPE JSON MICROLINK PCRE2 SPNG_STATIC TINYXML TINYXML2 XBOX_PROJECTM XBOX_WEBP".split()


def offline(cache):
    # Keep just the source paths. Reject missing entries before CMake can fetch.
    allowed = dict(re.findall(r"(?m)^FETCHCONTENT_SOURCE_DIR_([A-Z0-9_]+):\w+=(.+)$",
                              cache.read_text(encoding="utf-8")))
    deps = {}
    for name in DEPS:
        path = allowed.get(name, "")
        if not path or not Path(path).is_absolute() or not Path(path).is_dir():
            raise ValueError(f"Missing FETCHCONTENT_SOURCE_DIR_{name} in {cache}")
        deps[name] = Path(path).resolve()
    return deps


def configure(out, xbox, stage, objects, deps, selector, measured=False):
    # Give every consumer the same staged header. Restrict the optional RPC
    # selector to these two TUs so no stream instrumentation is compiled in.
    include = out / "release.cmake"
    addition = '''
    set_property(SOURCE "${XBOX_WEB_DIR}/rpc.cpp" xbmc/cores/XboxMP4.cpp
                 APPEND PROPERTY COMPILE_DEFINITIONS OMEGA_YOUTUBE_TRACE)
''' if selector else ""
    if measured:
        addition += '''
    set_property(SOURCE xbmc/cores/XboxMP4.cpp xbmc/cores/NXDKPlayer.cpp
                 xbmc/windowing/xbox/WinSystemXboxGL.cpp
                 APPEND PROPERTY INCLUDE_DIRECTORIES "${CMAKE_SOURCE_DIR}")
'''
    entries = "\n".join(f'      "{p.as_posix()}"' for p in objects)
    include.write_text('''if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  function(attach_playback)
    if(NOT KODI_XODK OR NOT CMAKE_BUILD_TYPE STREQUAL "Release" OR
       KODI_XEMU_RDRAND OR KODI_YOUTUBE_TRACE OR KODI_YOUTUBE_HARDWARE_TEST)
      message(FATAL_ERROR "Expected XODK Release without diagnostic modes")
    endif()
    target_sources(xbmc PRIVATE
''' + entries + "\n    )" + addition + '''
  endfunction()
  cmake_language(DEFER CALL attach_playback)
endif()
''', newline="\n")
    toolchain = xbox / "xodk/application/toolchain.cmake"
    paths = {"CMAKE_PROJECT_INCLUDE": include, "CMAKE_TOOLCHAIN_FILE": toolchain,
             "KODI_XBOX_FFMPEG_PREFIX": source("FFMPEG_PREFIX"),
             "KODI_XBOX_XSSH_PREFIX": source("KODI_XBOX_XSSH_PREFIX"),
             **{"FETCHCONTENT_SOURCE_DIR_" + key: val for key, val in deps.items()}}
    args = ["cmake", "-S", stage, "-B", out / "o", "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5", "-DFETCHCONTENT_FULLY_DISCONNECTED=ON",
            "-DKODI_XEMU_RDRAND=OFF", "-DKODI_YOUTUBE_TRACE=OFF", "-DKODI_YOUTUBE_HARDWARE_TEST=OFF",
            "-DKODI_XBOX_HD_MENUS=ON"]
    run(*args, *(f"-D{k}={v.as_posix()}" for k,v in paths.items()), cwd=out)


def build(out, jobs):
    run("cmake", "--build", out / "o", "--target", "xbmc", "--parallel", str(jobs), cwd=out)


def package(out, xbox, stage, target, measured=False):
    sdk = source("XODK_SDK")
    llvm = source("LLVM_BIN")
    target.mkdir()
    exe = target / "omega.exe"
    stripped = target / "stripped.exe"
    image = target / "xiso"
    image.mkdir()
    xbe = image / "default.xbe"
    # Compact a copy. The Ninja artifact stays intact for dependency audits.
    shutil.copyfile(out / "o/xbmc", exe)
    py("-I", sdk / "bin/check_kernel_imports.py", llvm / "llvm-readobj.exe", exe, cwd=out)
    py("-I", sdk / "bin/compact_unwind_tables.py", exe, cwd=out)
    run(llvm / "llvm-objcopy.exe", "--strip-debug", exe, stripped, cwd=out)
    run(sdk / "bin/cxbe.exe", "-OUT:" + str(xbe), "-TITLE:Kodi Omega XODK", "-LIMIT64MB:no",
        stripped, cwd=out)
    py(xbox / "xodk/tests/playback/lifecycle/verify_http_abi.py", exe, "--xbe", xbe,
       "--objdump", llvm / "llvm-objdump.exe", "--expect", "read-ahead", cwd=out)
    data = xbe.read_bytes().lower()
    for token in (b"yt-res.log", b"yt-stream.log", b"life.log", b"boot.utc", b"xclip"):
        if token in data:
            raise ValueError(f"Unexpected diagnostic string {token} in Xbox image")
    if measured != (b"screen.bin" in data):
        raise ValueError("Unexpected instrumentation in Xbox image")
    shutil.copyfile(sdk / "share/certificates/mozilla_ca_bundle.pem", image / "ca_bundle.pem")
    for name in ("media", "system", "userdata", "addons"):
        shutil.copytree(stage / name, image / name)
    return exe, xbe
