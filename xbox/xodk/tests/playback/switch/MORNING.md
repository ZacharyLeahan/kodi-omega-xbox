# January 2, 2027 · xemu overnight report

January 1–2 Eastern, approximately 22:40 through the last guest shutdown at 05:54. Isolated worktree from 64b8a56ae9, XODK SD menus, emulator RDRAND, debug logging and disposable disks. No physical Xbox, release or personal profile changes. Keep all three issues open.

## What changed

* [#49](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/49) · ded9f5630e fixes explicit scanning of configured music roots on a fresh library. The same empty 64 MiB setup went from zero albums to two albums with four ordered tracks. Both RAM sizes served the expected embedded art. ca447e7aba consumes bounded short forward seeks from the current local FLAC decoder position. The unrestricted emulator XBE SHA-256 is `93107d6a7b911a933d8aacc53f5d27921befe1f34e3dd9f8520e920b3f52fb0d`.
* [#11](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/11) · Captured free-memory samples and separate allocation failures. Neither heap trimming nor reducing the default placeholder demonstrated a repeatable benefit without drawbacks. Neither change ships in this branch.
* [#114](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/114) · Added reproducible audio fixtures, playback controls, cover verification, PCM comparison and regression checks. An idle dashboard alone cannot pass a case. Keep control timeouts, incomplete logs, worker errors, memory failures and underruns visible. See [protocol](README.md), [65 run records](runs.csv), [seek timings](seek.csv) and [PCM checks](windows.csv).

## Key results with the complete video schema

| Test | 64 MiB guest | 128 MiB guest |
| --- | --- | --- |
| FLAC control with original seek | Timeout on cycle 7 | Timeout on cycle 10 |
| Revised FLAC, seek, Next, Previous, natural end | 20/20 cycles, two startup icon allocation failures | 20/20 cycles, no logged allocation failure |
| HTTP fixture → MP3 album → 3.70 GB local AVI | 10/10, minimum sampled 648 KiB | 10/10, minimum sampled 52,612 KiB |
| Add FLAC before the AVI | 5/5 with title limit, minimum 1,524 KiB | Control timed out before completing cycle one, then after one cycle on retry |

Both ten-cycle runs reported zero video underruns at sampled checkpoints. The HTTP fixture used a host loopback server. Each movie played a short segment. These runs establish switching behavior only. They cannot establish physical LAN stability, movie endurance, fidelity or sustained frame rate.

The original seek missed the observation deadline in both controls. The revised player met it 40 times in the two FLAC runs. Successful observations had a higher median on 64 MiB and lower median on 128 MiB. The evidence supports more consistent completion on these fixtures. It does not establish a general speedup. In separate instrumented builds all 36 checked PCM windows matched host decoding across four complete runs. A separate sweep attempt missed a polling window. Audio output and TV rendering remain unverified.

## Remaining failures

The matrix spans different binaries, settings and workload lengths. Of 65 cases, 39 completed without a flagged error, 11 logged allocation failures, one reported an underrun, seven timed out awaiting seeks, four lost control responses, two timed out at startup and one returned an RPC rejection. One control timeout lacks a player log. No recovered log showed the historic decoder-thread or audio-device startup failure. The generated album and emulator differ from the original reproduction. No claim of a decoder fix or safe stock memory margin follows.

The extra three-cycle tests with the title limit set produced no clean comparison. refCap64 finished with an allocation failure. cap64 lost control after HTTP Stop. refCap128 missed the third seek. cap128 finished but logged a Games directory memory failure and sampled just 68 KiB free. An expanded guest with the title limit is a separate configuration.

For wait128 and wait64 only, extend the host RPC socket timeout during playback from 10 to 35 seconds and time each call. The expanded guest finished five mixed cycles and the limited 64 MiB guest finished three with another Games directory allocation failure. The longest observed calls took 2.703 and 3.281 seconds respectively. Neither run reproduced a response exceeding ten seconds. The earlier timeouts remain unexplained. Retain the original timeout for acceptance.

## Next checks

1. Correlate allocation failures with concurrent Home startup work and texture requests before changing cache policy. Capture pending RPC method, player transition and guest thread state at the first stalled response.
2. Follow the [hardware queue](../../../../HARDWARE-QUEUE.md) after owner recovery and separate authorization. Rebuild native controls, verify artwork and audible playback, test rapid seeks and Stop, then reproduce the historical file switch on real hardware. Reserve long LAN and memory runs separately.
3. Review the two player changes independently before merging. No release gate was cleared by these emulator results.
