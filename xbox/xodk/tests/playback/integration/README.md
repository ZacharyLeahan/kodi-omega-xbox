# Ordinary XODK playback checks

Use a fresh Ninja build from the [application instructions](../../../../README.md#xodk-application). None of the tests in this directory is linked into the title. Use the LLVM tools that built the XBE. Keep the unstripped packaged PE, the staged XBE, CMake cache and compiler versions together outside Git.

## Check the executable

Run from the Omega root, replacing WORK with an empty local scratch directory.

```sh
python -B xbox/xodk/tests/playback/integration/audit_release.py xbox/build/omega-xodk --report WORK/build.json
python -B xbox/xodk/tests/playback/lan/check_release_lan.py host WORK/http
```

The image audit is deliberately strict for the tested SDK, LLVM and Ninja build. It checks the actual machine code and symbol placements, masks documented i386 relocations, verifies the TCP checksum call chain, compares the HTTP reader and checksum disassemblies including relocations, and checks the HTTP allocation and destructor layout. It also compares the PE executable section to the final XBE. Diagnostic marker checks supplement the reviewed build inputs. A different toolchain or deliberately disabled optimization deserves a separate test record.

The HTTP test compiles both reader modes with mock socket and thread failures. To check the actual production cadence and disk headers with a host C++17 compiler, run the following in Bash.

```sh
for name in cadence disk alignment handoff; do
  c++ -std=c++17 -O2 -pthread -Ixbox/port/xbmc/cores \
      xbox/xodk/tests/playback/integration/$name.cpp -o WORK/$name && WORK/$name || exit 1
done
```

## Check stalled renderer recovery

Run `python -B xbox/xodk/tests/playback/integration/test_handoff.py` with a C++17 compiler on PATH. The harness compiles the current MP4 worker and presentation methods with deterministic time, renderer, demux and audio shims. It checks 15 scenarios including blocked audio tails and silent movies, future timestamps, slow but steady display, Stop, pause, seek and resume. Intentional stalls should terminate after more than four seconds of uninterrupted waiting for a due handoff. It does not emulate the Xbox kernel or real concurrent access.

## Paired HDMI capture

Follow the [single-operator schedule](../../../../HARDWARE-QUEUE.md) first. Keep the Windows companion for status and S3 input. Its default recording command only captures video. For A/V, use the same [companion FFmpeg input](https://github.com/ZacharyLeahan/espkvm-xbox/blob/6edfefeeddced7d5ac46bd582c4b987a347b8f40/tools/companion/xbox.py) with the paired HDMI output as a second stream on the **same DirectShow input**. Close competing capture programs. In PowerShell, identify the local device names with `ffmpeg -hide_banner -list_devices true -f dshow -i dummy`. Enumeration can exit nonzero. Set `$video` and `$audio` to the matching names and `$capture` to a new private MP4 path. Use a standalone FFmpeg with DirectShow, libx264 and AAC, plus ffprobe. A short authorized preflight uses

```powershell
ffmpeg -nostdin -hide_banner -n -f dshow -rtbufsize 128M -audio_buffer_size 20 `
  -i "video=${video}:audio=${audio}" -map 0:v:0 -map 0:a:0 -t 12 `
  -c:v libx264 -preset veryfast -pix_fmt yuv420p -fps_mode:v passthrough `
  -c:a aac -b:a 192k "$capture"
ffprobe -v error -show_entries stream=index,codec_name,width,height,avg_frame_rate,sample_rate,channels -of json "$capture"
```

Check actual frame spacing, a known visible event and stereo signal, including which device produced the sound. Do not synthesize a fixed output rate to cover missing samples. Start before the action and run past idle. Keep the original capture for scoring. The 12 s example only tests the chain. For long runs use a continuous paired process with a separately budgeted duration and finalization timeout. The companion wrapper limits a clip to one hour. Avoid an automatic end-of-file fast-start rewrite under a short watchdog. Preserve raw timestamps and check disk headroom. The candidate's [reference measurements](beta2/README.md#reference-and-sd-checks) do not calibrate a new chain or a new session.

## Observe the actual Xbox

1. Verify the dashboard digest and choose an unused title directory on E. Use a disposable portable profile, regular kernel and the 128 MiB test machine. Keep the existing dashboard, system time, display settings and firmware intact. Verify the title digest again after transfer. Follow the [Windows companion instructions](https://github.com/ZacharyLeahan/espkvm-xbox/blob/main/docs/WINDOWS-COMPANION.md). Use a fresh Cam Link frame and direct S3 input to confirm the visible state. The default companion video alone is silent. Include the corresponding HDMI stereo endpoint for this test.
2. Check the source against the [input list](../vlc/inputs.csv). Record the actual link at each endpoint. For a fully wired control use a private wired server that serves the unmodified MP4 with byte ranges. Acknowledge the launch once and leave playback alone until after the expected end. Record the full 720p60 signal, including startup, credits and return to idle. Preserve original receiver timestamps. Run control and candidate separately on the same source, port, display and console.
3. Use the [glyph validation](../labels/README.md) before reading the numbered Bunny master. Set the shell variables to the local file paths. Use a fresh working directory for the outputs.

```sh
p=xbox/xodk/tests/playback/labels
python -B "$p/digits.py" "$GLYPHS" "$CAPTURE" --out WORK/labels
python -B "$p/pairdigits.py" WORK/labels "$CAPTURE" --out WORK/holds.csv
python -B "$p/../integration/test_bunny.py"
python -B "$p/../integration/bunny.py" WORK/labels "$CAPTURE" --out WORK/film.csv
python -B "$p/clockmatch.py" "$SOURCE" WORK/labels "$CAPTURE" --out WORK/clock
python -B "$p/continuity.py" "$SOURCE" WORK/clock "$CAPTURE" --q5-full --out WORK/sound.csv
```

Omit `--q5-full` for Q3. The historical `--q5-tail` exception remains locked to the old 202-match excerpt. For full-film Q5 use all 19,037 distinct source labels, endpoints 0 and 19,036, 19,035 complete interior holds and the full audio gate. Reject capture discontinuities or label ambiguities as proof of ideal cadence. Report unmatched sound, silence and gaps separately. Check for deep mutes using the injected positive control. This screen cannot provide internal mixer counters or remove receiver bias.

The film score treats the first onset and last hold as potentially clipped. It measures source progress from the second distinct visible picture to the last. A two-refresh observation only counts as ideal when the next picture is consecutive. A long hold and a missing source ID are independent faults. The implementation rejects ambiguous, incomplete or reversed sequences. A valid comparison can still show a failed run.

4. [Exercise the controls](../labels/interactive.md) and check the first visible source times against the request timeline. Include a fresh launch after Stop and a second after natural completion. Use [motion matching](films/README.md) on the unnumbered Sintel and Tears of Steel files. Avoid extrapolating through still frames or duplicate pictures.
5. Return to the original dashboard. Check its running XBE digest, verify ownership of all scratch entries before removal, stop the private server and check the controller and live HDMI signal again. Keep raw logs, media, credentials, captures and local file paths out of commits.

See the [release criteria](../../../../NON-FUNCTIONAL-REQUIREMENTS.md) for timing, audio, quality and reliability thresholds.

See [the separate Beta 2 measurements](beta2/README.md) and [physical results and file identities](results/README.md) for the January integration runs. Test-only CSV summaries and recordings have different retention policies. Publish only aggregate rows after review.

## Screen the short codec controls

Use [pictures.py](../pictures.py) to generate the 20-second `b2420`, `h2420` and `m2420` fixtures. Run them separately and capture 1:1 1280×720 HDMI and stereo sound at 60 Hz with original timestamps. Keep each source basename. Example with Python 3.12, PyAV 19.2, NumPy and FFmpeg on PATH.

~~~sh
p=xbox/xodk/tests/playback
python -B "$p/pictures.py" b2420 --output WORK/charts
python -B "$p/integration/chart.py" WORK/charts/b2420.mp4 WORK/baseline.mp4 --out WORK/baseline.csv
python -B "$p/integration/verify_results.py"
~~~

The chart scorer requires 480 donor frames at 24 fps for the short inputs or 1,440 for the one-minute High profile `h2460` stress test. Review the raw ID count and timestamp checks before drawing conclusions. It scores only interior holds and reports the better of the two possible 3:2 phases. Power more than 24 dB below the median in an interior decoded AAC block is a warning. A repeating tone cannot determine absolute audio alignment. A host 24-to-60 fps control produced 480 distinct pictures and 478 correctly phased intervals.

The final command checks relationships among saved aggregate tables and the exact movie inputs. It does not read private recordings. Always replay camera scoring from the originals for an independent physical result.
