# Where playback stops

Ten [physical trials](physical.csv) used the original 128 MiB Xbox, regular kernel, 720p display, Windows companion, direct S3 controller and Cam Link. See the [executable identities](builds.csv) and [offline regression test](HTTP-ABI.md). All 10 returned to idle on the same boot. These runs validate lifecycle edges. Each diagnostic write and a deliberately synchronous GPU wait can perturb timing. Do not use their playback speed to rank decoders.

## Evidence

* In the three prior freezes the test-only incremental link used two incompatible definitions of the HTTP file class. The same images had working in-memory benchmarks because a decoder replay bypasses bookmark handling.
* In the repaired tests the stop path joined the movie worker, closed subtitles, saved the bookmark, destroyed the audio stream, released the audio subsystem, retired GPU resources, freed the codec, demuxer and AVIO contexts, released the network lanes, closed the file and dispatched the final callback. Native YouTube showed a factory allocation, status probe and destruction of the **same 104-byte object inside the bookmark call** on all four trials. This happened before the audio and GPU cleanup. The LAN worker closed before the file descriptor was released. The three direct-surface trials confirmed the final fence and released all three borrowed references.
* The original instruction pointer was lost at reboot. The demonstrable build error, a trace through the precise broken operation and repeated successful exits after repair give a strong explanation. The old images are unsafe to replay. No APU or GPU driver fault is established by this sequence.
* The initial 128 MiB xemu control passed six local launches. The same lifeCopy image as the Xbox then passed seven emulator launches, including a stop with a paused picture. One was MPEG-2. Only the six MP4 paths exercise the MP4 markers. Seek targets of 9,000 ms yielded 9,000 ms. This is a functional check, independent of hardware throughput.

### Reading the measurements

Each row is one OpenFile through the first completed CloseFile after decoding. The close duration excludes controller transport, RPC dispatch and the destructor's subsequent idempotent close. E.g. the paused local seek to 10,600 ms first drew 10,625 ms after a wait of 450 ms. An HTTP seek to 10,200 ms first drew 10,208 ms after 698 ms. A native 720p seek to 101,334 ms first drew 101,360 ms after 3,985 ms. Drawing on target can still take a long time.

B denotes a real S3 button press. Stop denotes the player command. EOF requires the worker to return successfully without a stop request, dispatch its end callback and retain no queued video. The direct EOF trial sought near the end of the real [25 fps stream](https://www.youtube.com/watch?v=IAkj32VPcUE), then ran through the natural end. The subsequent 74-second run started again at the beginning. Its last sample was only 68.491 seconds into the media. Fast mode trades away in-loop filtering. This test did not meet the speed target.

## Reproduce in isolation

1. Follow the [playback lab](../README.md) through the clean uSmooth queue variant and [fusion recipe](../../../player/pentium3-trial/fusion.md). Use the optional [ring](../../../player/pentium3-trial/ring/README.md) before inserting markers only for the direct comparison. Use an isolated application directory with its own profile and a correct clock for HTTPS. The UTC suffix denotes the lab launcher that corrected a stale console clock before opening YouTube. That setup code is excluded from the marker kit.
2. Work in a disposable copy of the staged source root. Put a copy of `xbox/xodk/application/addons/YouTubeStream.cpp` at its root. Add an empty `.playback-scratch` sentinel. Run `python mark.py STAGE` or `python mark.py STAGE --ring`. The script expects the queue sources and stops on an unexpected anchor. Discard a partial stage on failure.
3. Compile the modified sources with the stage root on the include path and the original add-on folder visible for the local stream headers. Use the instrumented stream translation unit in place of the original. Include every filesystem consumer and run the ABI test against the final PE/XBE pair. Keep OXOS off.
4. Retrieve `Q:\life.log` after each run. A new title boot resets its relative clock. Use `python audit_life.py life.log` on complete MP4 runs, including both seeks and genuine EOF. The checker rejects unmatched edges, an invalid return, missing presentation, a retained surface, a late worker exit, a failed fence or an invalid HTTP object at bookmark time. It intentionally expects one movie at a time and at most one seek per run. Use the raw trace separately when studying a failed open.
5. Validate the release again without markers or the extra glFinish. Preserve an exact binary identity and independently measure source delivery. Do not promote a GPU, audio or network change based on clean shutdown alone.

The trace contains transient thread and object addresses. Keep raw files private. The committed table contains timings and counts only.
