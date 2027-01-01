# Replay the dispatch audit

From the Omega root in PowerShell, use Python 3.11 or newer. Only the evidence consistency check is dependency-free.

~~~powershell
$kit = 'xbox/xodk/tests/playback/dispatch'
python -B "$kit/check.py"
~~~

## Target callbacks

Use your own retained unstripped executable and XBE. Install Unicorn 2.1.4 and Capstone 5.0.6 in a private Python environment. Set the [Release prerequisites](../release/README.md) and put the matching LLVM bin directory on PATH. Select an empty scratch output directory. The scripts never deploy a build or execute Xbox code natively.

~~~powershell
$work = 'xbox/build/dispatch-audit'
New-Item -ItemType Directory -Path $work -ErrorAction Stop
python -B "$kit/layout.py" "$work/abi.json"
if ($LASTEXITCODE -or (Compare-Object (Get-Content "$kit/abi.json") (Get-Content "$work/abi.json"))) {
  throw 'Inspect the FFmpeg target layout'
}
python -B "$kit/dispatch.py" $gateExe $gateXbe "$work/gate"
python -B "$kit/dispatch.py" $ordinaryExe $ordinaryXbe "$work/ordinary"
python -B "$kit/isa.py" $gateExe $gateXbe "$work/gate/isa.csv"
python -B "$kit/pixels.py" $gateExe $gateXbe "$work/gate/pixels.csv"
~~~

The recorded pair is diagGateLeanRingMixApuClipUTC and the fresh 9dd70f663995 Release with ring, lean, align, Part 2, pacing and priority. The [ABI test](layout.py) uses target C offsetof checks and extracts the codec enum and AVCodecContext field offsets from LLVM IR. [The replayer](dispatch.py) checks executable text against the PE, reads the XBE payloads, maps ordinary guest memory, runs av_get_cpu_flags and calls the linked initialization functions. The Pentium III model returned 0x100b (CMOV, SSE, MMXEXT and MMX). We use 8-bit H.264 4:2:0 and full resolution, default flags, zero lowres and the specified codec or explicit IDCT algorithm.

This is an emulation of the selected image and ABI. No pointer table was read back from a running physical Xbox. Profiles and hardware requests have separate identities. Static code classification follows direct branches to runtime boundaries like memcpy and memset. It counts each reachable instruction address once and distinguishes ordinary returns from prefixed returns. Pixel traces count executed instructions including repeated blocks. Neither metric predicts clock cycles.

## Host replay

Use the minimal x64 MinGW n9.1 host tree from the [Part 2 tests](../vlc/README.md) as FFMPEG_HOST, with GCC on PATH. Keep the configured headers and static libraries together. Use single-file progressive MP4 inputs with 8-bit 4:2:0 and one picture per compressed video packet. Each measured case runs twice. The first decode is a plain control. The other binds typed dispatch entries on the decoder buffer callback. Microsoft x64 assembly stubs increment counters then tail-jump to the original targets with all argument registers and the caller stack intact. There is no thread-safe sharing. This is a single-worker test.

~~~powershell
python -B "$kit/count.py" $env:FFMPEG_HOST "$work/host"
python -B "$kit/run.py" "$work/host/meter.exe" $movie "$work/counts/high" 480
python -B "$kit/run.py" "$work/host/meter.exe" $movie "$work/counts/highfast" 480 --fast
~~~

Repeat for the other [inputs](report/inputs.csv) using the corresponding label, mode and packet count. Each unique source digest and output digest is retained. The Fast option applies only to H.264 and disables filtering. The movie files are private and excluded. To exercise sub-8 H.264 motion and B-picture MPEG-4 quarter-pixel paths, the supplemental coverage controls used a single-thread FFmpeg 9.0.2 host build.

~~~powershell
$generator = @('-v','error','-n','-nostdin','-filter_threads','1','-f','lavfi','-i','testsrc2=size=640x352:rate=24:duration=3','-an')
ffmpeg @generator -c:v libx264 -preset veryslow -threads 1 -pix_fmt yuv420p -crf 13 -x264-params 'partitions=all:subme=9:8x8dct=0:bframes=2:ref=3' "$work/sub8.mp4"
ffmpeg @generator -c:v mpeg4 -threads 1 -pix_fmt yuv420p -q:v 3 -flags '+qpel+mv4' -bf 2 -mbd rd "$work/qpel.mp4"
foreach ($name in 'sub8','qpel') {
  python -B "$kit/run.py" "$work/host/meter.exe" "$work/$name.mp4" "$work/counts/$name" 72
}
~~~

## Historical observations

Use the original private p3-bench request files and probeCombo PE/XBE, the four ox25 captures, and both cDeepColorLayout1344 and cDeepLightColorLayout1344 PE/XBE pairs. The [measurement script](measured.py) checks these identities and uses the [existing packet boundaries](../p3/README.md). It reads the worker samples in the half-open wall-time interval of each packet at 733.333 MHz. The table of request keys includes the capture hashes and counts. The four timing windows must reproduce the prior sample-leaves totals.

~~~powershell
python -B "$kit/measured.py" $traces $captures $images "$work/measurements"
python -B "$kit/combine.py" "$work/gate" "$work/ordinary" "$work/measurements" "$work/counts" "$work/report"
~~~

All report paths must be fresh. Keep old recordings unchanged. A code change can shift addresses, timing, labels or ISA. Accept a comparison only after reviewing those differences. The primary verification command checks internal consistency of recorded text and counts. Replaying private inputs is a separate test.
