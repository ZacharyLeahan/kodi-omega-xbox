# Reproduce the Xbox playback trials

For new work use the [ordinary Release instructions](../../../README.md#xodk-application) and the [integration checks](integration/README.md). This folder preserves the lab configurations and negative results behind that build.

The older commands below require separately retained research revisions, dependencies and private fixtures. Their commit IDs may be absent from a checkout of the integration branch. Use the original experimental worktree at `ffd0db7ff7` or the specific compatible parent cited with the measurement. Applying the overlays to the integrated tree can duplicate code or change ABI boundaries. Each patch applies to a freshly prepared Xbox source tree at the version described in the [results](../../../VIDEO-CEILING.md). Keep the physical dashboard, installed settings and retail build directory separate. Do not use an xemu entropy build on the console.

## Measured builds

* The ordinary port includes the MPEG-2 storage provider. See [host tests](HOST.md) for reordered pictures, plane bytes, guard regions and seeking.
* The event trial keeps rendering on the application thread and lets the GUI wait for new pictures in fullscreen. It uses the full MMX recipe.
* The queue trial adds five pending pictures under the existing frame lock, a bounded presentation deadline, larger startup queues, 2 MiB of independent read-ahead for eligible private IPv4 .mp4 and .mpg files, prefetch and CABAC. It targets a 128 MiB XODK application with FFmpeg. It is a combined trial. No timing claim should be attributed to one change in isolation.
* For the final combined release (uRelease), apply pace.patch and reserve.patch in that order on top of queue-clean.patch. Pace tells the GUI when another MPEG picture is due and allows up to 90 ms of recovery before dropping a late upload. Reserve lets a 128 MiB Xbox with over 52 MiB available budget 64 pictures and 1.8 s of startup audio for fast 480p. The corresponding bounded player audio cap increases from one to two seconds for 480-line FFmpeg playback only. This does not change SDL or the SDK. The diagnostic runs pace and reserve each enabled one of these two extensions over the same queue trial.
* The counter patches add five-second and EOF snapshots to the corresponding clean patch. Each records elapsed and idle ticks, available memory and playback counters in the running title's yt-res.log. The player still has its ordinary diagnostic logging in the clean build.

## Build on Windows

Follow the [Pentium III recipe](../../player/pentium3-trial/README.md) through generating the objects and setting the environment. For the queue variant also run cache.py and cabac.py. Prepare a disposable stage under xbox/build with the usual prepare.py. It must contain the same files as xbox/port for all paths in the patch. Never apply these patches to the working source. Make a separate stage for each variant or restore the prepared sources between tests. Reusing a modified stage can contaminate measurements.

From the Omega root, use the variables from the recipe before its configure command. The following example enables queue playback with the extended format selector and no additional counters. Omit the additional patches to reproduce just the original timed queue. The CMake include scopes the selector macro to the RPC command and decoder so no streaming trace is written. Leave the three testing flags off for that build.

~~~powershell
$test = 'xbox/xodk/tests/playback'
$prefix = [IO.Path]::GetRelativePath($PWD.Path, (Resolve-Path $stage).Path).Replace('\','/')
if (!$prefix.StartsWith('xbox/build/') -or $prefix.Contains('..')) { throw 'Expected a disposable stage' }
git apply --check "--directory=$prefix" "$test/queue-clean.patch"
if ($LASTEXITCODE) { throw 'Unexpected staged sources' }
git apply "--directory=$prefix" "$test/queue-clean.patch"
if ($LASTEXITCODE) { throw 'Stage patch failed' }
Copy-Item "$test/clean-select.cmake" $work
$include = (Join-Path $work 'clean-select.cmake').Replace('\','/')
~~~

Add `-DKODI_XBOX_HD_MENUS=ON -DKODI_YOUTUBE_TRACE=OFF -DKODI_YOUTUBE_HARDWARE_TEST=OFF -DKODI_XEMU_RDRAND=OFF` to the Release configuration. Follow the standard import check, unwind compaction, strip, cxbe and asset staging steps. Verify the XBE after transfer. Confirm yt-res.log and yt-stream.log are absent from the executable. The release selector remains a lab feature. Restoring a normal build also removes the CMake project include and all stage patches.

For an instrumented run apply queue-counters.patch to the corresponding clean queue stage. If pace.patch was also applied, use pace-counters.patch instead. Apply the selected counter patch last. The reserve patch works with either option. Use cabc.cmake directly as the project include. Enable both KODI_YOUTUBE_TRACE and KODI_YOUTUBE_HARDWARE_TEST on hardware, with KODI_XEMU_RDRAND off. For event-only use the two event patches in the same order and full.cmake. In an uninstrumented event build change the include inside the scratch copy of clean-select.cmake from cabc.cmake to full.cmake. A separate ceiling.inc fragment can be inserted just above the prebuffer initialization inside CXboxMP4::Run in an instrumented build. It drains the input, times video decode and discards the output. It cannot play media.

## Count pictures independently

Use Python 3.9+ and a recent FFmpeg with libx264, lavfi, drawbox and native MPEG encoders on PATH, or set FFMPEG to the executable path. Neither the application nor the file server encodes video. The fixture generator writes new files only.

~~~powershell
python xbox/xodk/tests/playback/pictures.py b3020
python xbox/xodk/tests/playback/pictures.py b3020 --capture .\recording.mp4 --timeline .\timeline.json
~~~

b denotes x264 Baseline with fastdecode, h ordinary x264 High, p MPEG-4 Part 2 and m MPEG-2. The next two digits are fps. The remainder is length in seconds. The m2560 trial uses --no-b. The 36 and 40 fps Part 2 trials used existing unused test library slots with URL aliases p2560.mp4 and h3020.mp4. The CSV uses the actual generated source names p3620.mp4 and p4020.mp4 with their SHA-256 hashes. Use exactly the same bytes on disk and on a passive HTTP server supporting byte ranges. Record the SHA-256, not just the encoder settings. The source is a moving test chart. After eight seconds the entire crop also moves rapidly in two axes. The left marker and thirteen bits encode the source frame number. Generate a host control first and check every ID. Use 1280x720 capture at 60 fps with no zoom, crop or overscan. Confirm the decoded recording duration and capture frame count independently. --rate sets the nominal time conversion. Use actual timestamps for variable-rate recordings. Unreadable frames or missing capture frames can underestimate the number shown. A jump during an intentional seek is expected.

On each trial start the Cam Link recording before playback. Log the selected format and acknowledge time. Leave the Xbox alone until EOF or one end-of-window status read. Stop playback afterwards and retrieve only the appended log. Compute CPU from differences in title elapsed and idle ticks over the same interval, media speed from the audio clock divided by playback wall time, and presentation rate from distinct player handoffs. Split the timeline at every seek. Keep any per-clip counters separate from display refresh and the independent barcode audit. A start acknowledgement does not time the first displayed picture. A free-memory reading after EOF is not a peak measurement.

For XODK profiling boot the test kernel transiently, match its IP and the unstripped symbols to the XBE, and capture CPU at 500 Hz for nine seconds after four seconds of playback. Reboot to the normal kernel for release recordings. Never infer Pentium III timing from xemu. No profiles, credentials, generated binaries or captured third-party video belong in a public commit.



Use counters.py with one run's new log lines after separating any seek. Supply the verified local copy of the same XBE. The optional expected count is compared at EOF. It does not replace the HDMI audit.

~~~powershell
python xbox/xodk/tests/playback/counters.py .\one-run.log .\trial.xbe --expected 1800
~~~

The additional clean reference uSmooth applies coverage.patch last on top of uRelease. This changes only the FFmpeg movie queue's depth and audio-covered presentation horizon. It leaves a paused picture or YouTube on the original deadline policy. Verify the single-run maximum-hold result across repeated clips before changing the default.
