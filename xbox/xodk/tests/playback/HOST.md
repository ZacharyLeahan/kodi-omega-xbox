# MPEG-2 queue and HTTP read-ahead host tests

Keep `run.py`, `provider.cpp.in` and `ring.cpp.in` together. The runner extracts
production code into small host programs in a temporary directory. Changes to
the extraction boundaries need a corresponding update in `run.py`.

Use Python 3.9+, an x86-64 GCC or Clang C++20 toolchain with POSIX threads,
and FFmpeg with the lavfi testsrc2 filter and MPEG-2 encoder. On Windows use
the MinGW-w64 compiler with its bin directory on PATH. Override executables
with `--cxx g++` or `--ffmpeg /path/to/ffmpeg`. The LAN test needs no FFmpeg.

## Run from the Omega repository root

Run from the Omega root with the checked-in player for the storage test. Run the LAN test
on a scratch source tree after applying the queue trial described in [README.md](README.md).

```sh
python3 xbox/xodk/tests/playback/run.py --only provider
python3 xbox/xodk/tests/playback/run.py --port "$STAGE" --only lan
```

## Coverage

* The provider test runs two instances of the vendored XODK MPEG decoder
  through Kodi's host file shim. It compares unmodified output to the five-slot
  provider frame by frame, including timestamps and all visible Y, Cb and Cr
  bytes. It checks guard regions and retained pictures, discards every seventh
  decoded frame to exercise slot reuse, and resynchronizes at 1.0 and 0.3 s.
  Generated streams cover 320×180, 720×480 and 1280×720, with B frames,
  without B frames, and interlaced with alternate scan.
* The LAN test drives the actual worker with deterministic mock socket calls.
  It checks byte order over eight streams of more than 8 MiB each, short
  reads, would-block retries, ring wrap, buffered forward skips, truncation,
  cancellation during a stall and a full ring, and a single byte followed by a
  stall. The last case must return the available byte within 1.5 s.

These tests cover queue and buffer correctness on the host. They do not
exercise rendering, physical networking, HTTP Range reconnection, the Xbox
scheduler, actual audio sync or sustained playback performance.
