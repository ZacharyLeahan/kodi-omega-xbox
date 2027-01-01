# Returning inactive decoder surfaces to the bank

Optional XODK experiment for the three-set Omega renderer. The question is whether dropping the two inactive readers sooner reduces the CPU uploads that follow a full decoder queue. No changes to decoder lead, output cadence, filtering, audio policy, allocation limit, SDK installation or normal builds.

## Findings

The physical local Big Buck Bunny Q3 baseline recorded 14,199 direct draws of 19,037. Fast draws ended at 689 us, slow draws started at 5,569 us and their group sizes exactly matched the header totals. The first 64 timing classes matched the host model at a lead of 14. Timing alone cannot identify an individual copy or its cause.

| Source interval | Draws | Local slow draws | LAN slow draws |
| --- | ---: | ---: | ---: |
| B3, 0 to 20 s | 600 | 163 | 161 |
| B3, 543 to 562 s | 570 | 51 | 0 |
| B3, 586 to 605 s | 570 | 27 | 0 |
| S3, 848 to 867 s | 456 | 114 | 0 |

The B3 LAN run had 7.339 s of missing mixer samples over the film despite all draws falling into the fast group in those two demanding windows. Expect gains mainly where the decoder stays comfortably ahead. Reducing queued pictures to force a lower copy rate could make burst tolerance worse. Evaluate that separately if needed.

The host generated 1,400 1280x720 MPEG-4 pictures per case at a fixed number of outstanding pictures including the next draw. The prior GPU fence was complete by the next draw. Slots were limited to 13 at this geometry. The harness exercises the actual reference and selection code but does not decode a movie.

| Simulated lead | Existing copies | With retirement |
| ---: | ---: | ---: |
| 10 | 0 | 0 |
| 12 | 232 | 0 |
| 13 | 321 | 107 |
| 14 | 397 | 199 |
| 17 | 574 | 410 |

At lead 14 the original ring typically has 10 slots available behind its three readers. Early retirement makes up to 12 available. Queued pictures and the retained current reader still cause some overflow. Codec references, crop alignment, CPU allocation failure and actual semaphore latency can alter this balance. The change makes memory reusable inside the bank. The bank still owns the physical pages until teardown.

## Safety and review

* One renderer owns the texture names, GL context and ring under the player frame lock. Run with that context live and the GPU acquired. Never call after loss of the context, in shutdown, from an interrupt or on the decoder thread. The SDK reports fences passed after driver shutdown. This trial requires normal serialized GL lifetime.
* A new successful draw may retire only inactive sets. The current set remains intact even on CPU fallback. A pause redraw uses the same picture and extends its fence. No new picture, seek discard or failed draw alone can trigger the loop. Existing final drain and timeout quarantine are unchanged.
* In the pinned SDK, glEnd runs EndPrimitive and DrawUnmeasured. WriteDirtyState updates sampled stages before MarkTexturesUsed records each texture use. XboxVideoFence calls FenceUses immediately after the draw. This assigns the same back-end semaphore to all pending uses. The later swap fence cannot change an already-cleared use. A missed pending-list allocation leaves the pending flag set, so retirement refuses the set.
* Before mutation, all three names must resolve to independent linear borrowed L8 regions in the retained allocation. The function verifies bounds, plane order, pitch, level geometry, a nonzero passed fence and exact agreement with each texture's last use. Pending draws, a different fence, texture-unit bindings, emitted stages, framebuffer attachments, back-buffer bookkeeping and palettes veto retirement. A refusal keeps the held reference and original ring behavior. No wait, forced unbind or additional GPU allocation is introduced.
* The SDK's FreeTexture borrowed path removes back-buffer bookkeeping and resets storage. Palette memory is null and its use is idle. No decoder allocation enters GPU free or deferred free. Clear the level, use and two address-bearing memos, invalidate derived state, retain texture objects and parameters, then unref the old AVBuffer. A recent-name lookup still finds the same object with empty storage. FFmpeg's last reference callback alone can make a still-owned slot available for the decoder's atomic acquisition.
* Pick rotates through the three sets. An empty set must pass a fresh three-plane XboxBindVideoPlanes attachment before drawing. The existing physical DMA limit, aligned pitches, guard rows, cache flush and copy fallback remain. No use of a retired mapping is needed to restore a paused image.
* The limits remain 24 slots, 20 MiB total page-rounded contiguous memory and at least 12 MiB available after a new allocation. At the simulated MPEG-4 geometry each slot uses 1,560,576 page-rounded bytes with pitches 1408/704/704. The GPU cut-off remains 0x03FFAFFF even on a 128 MiB Xbox.

## Reproduce locally

Use Python 3.11+ with assertions enabled, MSYS2 MinGW GCC/G++ with C++20, LLVM 21.1.8 and the exact XODK v0.1.16-BETA package. Use the Omega playback lab Release recipe and a private copy of a generated three-set stage. For the measured comparison enable the movie meter with audio and ring support. Keep the SDK source, package and compiler separate. Use new output directories for every invocation.

The examples run from the kit folder in PowerShell. Set $Stage to the staged Omega source root with xbmc/cores, $Ring to xbox/xodk/player/pentium3-trial/ring and $Work to a new scratch root outside the stage. Use the environment variables from the Release recipe.

~~~powershell
$Src = Join-Path $env:XODK_SOURCE src
python -B test_report.py
python -B host.py --stage "$Stage" --ring "$Ring" --source "$Src" --ffmpeg "$env:FFMPEG_REF" --out "$Work/host"
python -B coff.py --adapter-only --source "$Src" --cglm "$env:CGLM_ROOT" --llvm "$env:LLVM_BIN" --sdk "$env:XODK_SDK" --out "$Work/adapter"
~~~

The host requires a measured stage. It copies four files to scratch, then extracts the actual bank, ring, draw policy, attach and retirement code, FFmpeg n9.1 buffer.c and XODK resource, texture and fence functions. Assertions cover delayed fences through wrap, a swap after each direct draw, current aliases, repeated pause, stale and pending uses, failed third-plane checks, binding and framebuffer retention, seek discard, denied attachment, CPU fallback, rebind and clone lifetime. Host substitutes include the GL registry, texture selection, physical memory, cache flush and time of command completion. This test cannot establish video quality, real synchronization latency or Xbox speed.

For a clean private stage place an empty .playback-scratch sentinel in its root. The measured recipe may already have created it. Use a fresh stage for each command below. The helper refuses changed anchors and a repeated patch. No counters are added by the third command. Starting with an instrumented stage would still leave its existing meter in place.

~~~powershell
python -B stage.py "$ControlMeasuredStage" --counts --control
python -B stage.py "$TestMeasuredStage" --counts
python -B stage.py "$TestCleanStage"
~~~

Compile every unit including the changed XboxPlanarVideo.h. In the tested build this means XboxMP4.cpp, NXDKPlayer.cpp, Application.cpp and XboxMpeg2.cpp. Keep the original three-set bind.o in all arms. Add exactly one adapter/retire.o before libxodk.a for the two retirement arms. Keep all decoder objects, audio settings, video mode and drive inputs identical. The adapter uses private SDK layouts. source.sha256 pins the relevant SDK source files after normalizing CRLF. The build verifies libxodk.a and resolves all six imported symbols. Do not reuse the object with a different SDK.

To replay the optional incremental lab build, $Ninja must point to the paired Release build.ninja and $Rsp to the existing lab response file with one absolute forward-slash object path per line and hashed application object names. Supply the small staged overlay used to produce those objects. This route is specific to that build layout.

~~~powershell
python -B coff.py --stage "$Stage" --ninja "$Ninja" --rsp "$Rsp" --source "$Src" --cglm "$env:CGLM_ROOT" --llvm "$env:LLVM_BIN" --sdk "$env:XODK_SDK" --out "$Work/objects"
~~~

Use manifest.csv to replace exactly the original XboxMP4 object with control.obj or retire.obj. For retire.obj also replace the three other header consumers and add retire.o. The bare.obj variant omits the new counters only. The helper compares executable sections of the rebuilt original and the three other consumers against the response file. It neither links nor publishes. Keep complete XBE identities, run the HTTP ABI check on each PE/XBE pair and verify matched media before comparing results.

## xemu functional probe

Use a fresh private 128 MiB disk overlay per arm from the same base, isolated loopback services, verified title and source hashes, matching display settings, no OXOS and a separate writable application profile. Check Home and reported RAM before playing. Keep guest-only configuration out of console packages.

1. Play the 20 s local 1280x720p24 H.264 chart. Confirm actual progress, pause, inspect the picture, hold for 1.4 s and confirm position stays within 80 ms.
2. Seek to 45% while paused. Verify 8.95 to 9.10 s, the first picture's logged PTS and a second paused hold. Inspect luma, chroma and edge patterns before and after the seek. Resume past 9.2 s, stop and verify idle Home and a responding player. Save each screen.bin before opening another movie.
3. Replay from zero through natural EOF on the same boot. Confirm 480 unique source timestamps, a successful swap and scanout for each, no lost events, no unexplained copies and the same slot count. Repeat stop during pause and alternate local codecs to exercise resource cleanup. A final drain timeout, unexpected reuse, visual corruption or regression in audio blocks promotion.
4. Repeat the matched B3 opening and both high-demand windows on physical hardware with the regular kernel. Compare sustained decoder time, CPU idle, mixer gaps, scanout cadence, free memory and the analog of these controls on clean builds.

The archived xemu EOF screens for the first chart showed 480 unique timestamps each, 13 slots each and no busy or unattributed copies. The original had 258 direct draws and 222 bank mismatches. Retirement had 320 direct draws, 160 mismatches and 319 early releases. This exercises the actual SDK fence agreement in the guest. It does not measure Pentium III timing or certify image fidelity. These observations concern the two EOF traces only.

| SHA-256 | Input |
| --- | --- |
| 440b66ce03462360147333d5680f86934c8a8a4c177e656ed84233b7d87a02ad | xemu executable |
| c1952e2e771cdb4e74cb15e5ea16c2defad693df552341f448f8547afc7ac002 | local chart |
| 02754067cff9c84a3af2407fc766ee7d31af6f262b191e57832688f730c9c025 | control XBE |
| f8c2a4c8e62db55613e736aa0b5e21480619e062291ff115f853a5ee51ca754e | retirement XBE |
| fbffe79266be796db3b59eec6bc5c1297f4ce0c42c47a3213bedc23e4bcdd36a | control EOF screen |
| b23ced1efabbb0499a1223ff8698ab3c9bab780cbcbb62f43ec3e9ee83c3cd89 | retirement EOF screen |

## Audit format

~~~powershell
python -B report.py control.bin retire.bin
python -B report.py control.bin retire.bin --window 0 20 --window 543 562 --window 586 605
~~~

Read only complete MovieAudit files with 36-byte events. The parser emits JSON lines. Word 56 counts successful copies whose picture failed the bank match in its low 16 bits and busy-set copies in its upper 16 bits. The remainder can include no bank, unavailable AVBufferRef, attachment failure or draw failure. Word 62 contains early releases in its low 16 bits, final allocated slot count in bits 16 to 23 and mode tag 0xA1 for control or 0xA2 for early retirement. A bank mismatch alone cannot distinguish slot exhaustion, unsupported layout and ordinary CPU storage.

The event format has no per-row direct flag. Timing groups are shown only if a 2 ms split gives the observed totals and the groups are separated by at least 1 ms. Windows use source PTS, inclusive start and exclusive end. Excess is slow wall time above the global fast median. Descheduling, work overlap and decode lead prevent interpreting this as guaranteed CPU time saved. Preserve the normal movie audit for scanout and sound acceptance.

## Credits

Omega application helpers follow GPL-2.0-or-later and the existing Kodi and Xbox playback code. The MIT retirement adapter builds on the XODK contributors' GL implementation and Omega's existing borrowed-plane binder. Retain LICENSE-XODK.txt. Review [texture images](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/engines/opengl/texture/images.cpp), [GPU use tracking](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/engines/opengl/state/resources.cpp), [back-end fences](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/graphics/gpu/fences.cpp) and the [matching cglm revision](https://github.com/recp/cglm/tree/144d1e7c29b3b0c6dede7917a0476cc95248559c). The host uses the locally supplied [FFmpeg n9.1 AVBuffer implementation](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavutil/buffer.c) under its LGPL-2.1-or-later terms. Credit to xemu contributors for the guest test environment. No binaries, SDK, system images or media are included.
