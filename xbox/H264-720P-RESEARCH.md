# A full film at 720p24 on the original Xbox

[Playback target #125](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/125) · [Roadmap #117](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/117) · [Engineering handoff](CODEX-HANDOFF.md) · [Optimization ledger](VIDEO-OPTIMIZATION-LEDGER.md)

**Decision, January 1, 2027.** Preserve the research now. Start measurements in phase 4 after Beta 2, the Redux comparison and both [Playback Atlas](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/120) comparisons. Keep the released image and historical scores fixed. These proposals neither reserve hardware nor authorize a run.

This is an edited engineering version of the project owner's Deep Research report, *Original Xbox — a cycle-budgeted route to full-quality 720p24 H.264 High Profile + AAC*. Its public baseline is [3d860627](https://github.com/ZacharyLeahan/kodi-omega-xbox/tree/3d8606276171bb512f625c438405707c60d0ed44). The local binary check below supplements that report. Timing numbers come from the linked historical records. No new playback result is claimed.

## What would count as success?

Play one pinned, openly licensed film from startup to natural EOF on a physical 733 MHz, 128 MiB Xbox. Use 1280×720 progressive, 24.000 fps, 8-bit 4:2:0 H.264 High Profile and stereo AAC. Decode locally at full quality on the regular kernel. Qualify disk first and the same original bytes over fully wired range HTTP separately. Keep CPU decode and any hybrid reconstruction results separate.

Choose a native 24 fps Big Buck Bunny edition under the [open movie policy](OPEN-MOVIES.md). Verify picture and soundtrack rights. Preserve the numbered Sunflower 30 fps Q5 reference. Pin source and output hashes, encoder revision and command, frame count, PTS/DTS, crop, color range and matrix, AAC trims, channel layout and sample rate. Inspect the coded tools in the stream, including CABAC or CAVLC, B pictures, reference counts, weighted prediction, 8×8 transforms, filtering, GOP and rolling bitrate peaks. A profile label alone cannot establish which operations occur.

Freeze the input before tuning. Report easier encodes separately. Preserve all coded samples, motion rounding, filtering and audio. Switching to Fast, dropping non-reference pictures, approximating pixels or transcoding on a server invalidates the comparison. A successful run supports only that film, encode, build, hardware and transport.

## Where the time goes

At 733 MHz each picture has 41.667 ms for the entire player. That is 30.542 million nominal clocks, or 8,484 per macroblock across 80 × 45 blocks. Each extra millisecond costs 733,000 clock-equivalents. Wall time includes waits and preemption. Use measured busy cycles only when a counter has been validated on this processor.

| Existing result | What it means for the next trial |
| --- | --- |
| [Clean integration XBE 34925daf](xodk/tests/playback/integration/results/README.md#companion-tests), one-minute High chart, 21.90 visible fps disk and 21.54 HTTP | About 4.00 and 4.76 ms per picture over budget, equivalent to 2.93M and 3.49M clocks. Disk needs 9.59% more throughput or 8.75% less elapsed time. The 20-second Baseline pass uses different tools. |
| [Historical 24 fps trace](xodk/tests/playback/pair/README.md), packets 600–950 inclusive | Decode took 17.889 s for 14.625 s of content. P pictures contributed 1.979 s of excess and B pictures 1.171 s. Two I pictures contributed only 0.113 s. B packets averaged 865 bytes and 46.97 ms. |
| Same trace, 100 packets starting at 720 | 5.625 s, equivalent to 17.78 fps. An average picture in this interval needs 10.69M fewer nominal clocks to fit one period without queue credit, even before audio and display. |
| [Fast selector model](xodk/tests/playback/spatial/physical.md) and [input table](xodk/tests/playback/capacity/envelope.csv) | Even picking the fastest repeat for each packet with perfect foresight and ten periods of lead leaves a 20.82% throughput gap, about 1,833 clocks per block. Charging an illustrative 2 ms per packet raises the gap to 26.67%. No executable achieved that synthetic selection. |

For a matched unpaced pair, compute nominal clocks saved per picture as `733000000 × (control_seconds − trial_seconds) / pictures`. Never add the estimated gains below. Several proposals touch the same data and the hard interval can move after a change. The [capacity model](xodk/tests/playback/capacity/README.md) grants optimistic lead. Verify actual available surfaces, B-picture reorder, decoded references, audio lead and GPU fences. Ten extra 1408/704-pitch pictures alone would occupy about 14.5 MiB before guards.

### What the binaries establish

The [dispatch inventory](xodk/tests/playback/dispatch/README.md) found 356 populated slots among 369 inspected. Its 210 integer-only entries span multiple codecs. The 96 H.264 luma entries already have adapted implementations. Several wide weight functions with a C suffix execute MMXEXT. Ordinary IDCT add and deblocking callbacks already have SIMD paths. Count active instructions and callers before replacing a routine.

The [historical worker profile](xodk/tests/playback/dispatch/report/groups.csv) covered 12,899 samples on an older **Fast** 25 fps build. Luma interpolation took 24.92%, chroma motion 13.37%, CABAC labels 9.12%, prefetch labels 8.17%, cache filling 5.09% and named intra prediction 0.68%. Fast disables in-loop filtering. Its 0.17% loop-filter label share says little about Normal. Inlining, preemption and unresolved samples limit attribution. [Host callback counts](xodk/tests/playback/dispatch/report/inventory.csv) indicate coverage only.

**Local frozen image check.** The [candidate](BETA2-CANDIDATE.md#frozen-image) at `24f10dd849` has XBE SHA-256 `c535b0a32508f74685f6a3cb4fbfdee37e390055a9c97d29d62b01791f73b63a`. Its local `fastcache.o` hashed to `61e4ad6782d63405c1a9cce36d95d6483eb683f73bbe71ff94fc6bcbaf44a046`. The symbol-bearing image placed `_ff_h264_decode_mb_cabac` at `0x110b0` and `_get_cabac_inline_x86` at `0x17820`. The 144 bytes from the latter symbol to the next matched exactly once at XBE file offset `0x7820`. This establishes helper presence. It cannot establish runtime frequency or identify every parser path. Recheck the actual phase 4 build using [object selection](xodk/player/codecs/build.py), the link map, section hashes, disassembly and a separate diagnostic trace. The general FFmpeg configure flags alone cannot answer this question.

## Nine approved investigations

The numbering follows the approval list. Begin with the baseline, then rank by time recoverable in the limiting interval. The estimates are hypotheses from the supplied report, in millions of nominal clocks per picture. Zero gain or a regression is possible for every row.

| Work | Planning estimate | First decision |
| --- | --- | --- |
| [#126 Research record](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/126) | — | Maintain this index. Record actual outcomes and rejections in [#116](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/116) and the [journal](PLAYBACK-JOURNAL.md). |
| [#127 Pentium III measurements](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/127) | — | Freeze the film, verify active code and measure Normal before selecting a kernel. |
| [#128 Deblocking](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/128) | 0.3–2.0 | How much time goes to preparing edge strengths versus filtering samples? |
| [#129 Motion prediction](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/129) | 0.4–1.8 | How often can adjacent partitions safely share work in the hardest scenes? |
| [#130 Memory layout](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/130) | 0.2–1.5 | Does changing stride or plane offset alone reduce elapsed time? |
| [#131 Assembly](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/131) | 0.03–0.6 for intra/DC | Which remaining scalar operations account for real time or isolated stalls? |
| [#132 Entropy and metadata](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/132) | 0.2–1.0 entropy, 0.2–1.2 metadata | Which repeated decisions, loads or spills survive in the linked parser? |
| [#133 Audio and delivery](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/133) | 0.05–0.6 | Which work competes with the decoder when its ready queue empties? |
| [#134 NV2A feasibility](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/134) | Unknown | Can a batch produce exact samples and still beat CPU time including synchronization? |

### Establish the baseline first

Use the [release procedure](CODEX-HANDOFF.md#build-and-verify) and [paired HDMI method](xodk/tests/playback/integration/README.md#paired-hdmi-capture). Carry forward relevant measurement findings from [XBDK and Sunshine #121](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/121) and the pinned Redux comparison. Verify counter units, resets and observer cost before comparing platforms. Pin both binaries, SDK, toolchain, FFmpeg objects and patches. Give clean, diagnostic and OXOS images distinct run identifiers.

1. Obtain independent full-quality software reference frames and audio. Save compressed payload digests and timestamps, visible Y/U/V hashes in presentation order, post-filter reference hashes in decode order and PCM timing. Keep media private.
2. Repeat the High chart, Baseline and MPEG-4 Part 2 controls. Trace the frozen film separately. For the older 1,100-packet sequences use half-open intervals `[553,1017)`, `[720,820)` and `[600,951)` at 24 fps and `[648,1100)` at 25 fps. These indices belong only to those exact inputs.
3. Measure packet wait, entropy, motion metadata, prediction, transform/add, filter setup, filter pixels, allocation/copy, GPU wait, AAC, mixer and idle. Aggregate by batch or row in diagnostics. Separate elapsed time from CPU activity and avoid summing nested timers. Match call counts to the same trace. Use the normal kernel for scores.
4. Compare decode-only time with whole-player time. Identify where the queue first runs out and the largest cumulative delay. A 27 fps unpaced mean is a possible planning target only. Reordering, audio deadlines and long expensive sequences can still prevent playback.

### Deblocking and motion

Start with FFmpeg's [slice orchestration](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_slice.c), [loop filter](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_loopfilter.c) and [motion template](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mc_template.c). The function name `ff_h264_filter_mb_fast` is distinct from the player's Fast setting.

- Count zero, weak, strong and mixed boundary strengths by plane and direction. FFmpeg already skips several zero-work cases. Compare a compact row of retained motion and residual metadata only where it replaces demonstrated reloads. Check actual reference identity, swapped B lists, QP thresholds, neighboring slices, field and concealment fallback. Preserve vertical-before-horizontal ordering. Compare strength arrays and every filtered reference.
- Within one macroblock, count adjacent blocks with identical references, motion vectors, phases, weights, offsets and boundary treatment. Try a combined operation only for supported width and height. Retain original partition metadata for later filtering. Include eligibility and fallback costs. Separately test rolling signed tap rows and a fused final prediction/residual write. Preserve negative six-tap lobes, intermediate precision and exact rounding before clipping.
- Avoid repeating [paired chroma](xodk/tests/playback/uv/physical.md), [shadow tiles](xodk/tests/playback/tiles/README.md) or [check-heavy B-skip](xodk/tests/playback/spatial/physical.md) unchanged. Direct weighting gained 0.348% overall but only 0.004% on the difficult 24 fps interval. A faster opening does not justify adoption.

### Surface layout and assembly

Compare legal 1344/672 and 1408/704 byte pitches with the same code, kernel and input. Vary aligned plane offsets separately. A hypothetical 128-set cache with 32-byte lines repeats a row's set after 64 rows at 1344 bytes and 32 rows at 1408. Validate the model before assigning a cause. Record actual addresses, strides, split loads, padding, scratch overlap, memory minimum and renderer route. Test dispersed references, direct sampling, fences and retirement. Reject a layout that wins by silently changing copy or display mode. [Existing pitch trials](xodk/tests/playback/p3/assembly/README.md) and [early prefetch losses](xodk/tests/playback/early/physical.md) constrain the design.

Use the [removal inventory](xodk/tests/playback/dispatch/history.csv) and [current codec credits](xodk/player/codecs/README.md). Rank scalar intra directions, luma and chroma DC transforms, narrow weights and edge handling by measured impact. Check the [intra parent](https://github.com/FFmpeg/FFmpeg/blob/3221aba87989742ea22b639a7bb4af69f4eaa0e7/libavcodec/x86/h264_intrapred.asm), [DSP parent](https://github.com/FFmpeg/FFmpeg/tree/55d8618a4772513125678c9098fa6ca77dfdb3c3/libavcodec/x86) and [Libav luma DC lead](https://github.com/libav/libav/blob/master/libavcodec/x86/h264dsp_init.c) before implementing one leaf. A declaration alone does not establish compatibility.

Compare the compiler's Pentium III output against MMX, MMXEXT or SSE1. Inspect spills, partial-register dependencies, instruction footprint, alignment, branch layout and load scheduling. Use a placement-only relink control. Exclude SSE2, 3DNow and approximate interpolation. Verify MMX cleanup before x87, rounding modes, bounds, all legal strides and unaligned inputs. Vary code placement independently from memory layout.

### Entropy, metadata and audio

Trace [CABAC residual decoding](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_cabac.c), [motion caches](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mvpred.h) and [direct motion](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_direct.c). Compare the [existing entropy trials](xodk/player/pentium3-trial/entropy/) with the actual selected object. Count unit levels, escapes, bypass bins, refills and spills. Test common-case branch ordering, index representation and cold escape handling separately. Keep checked reads and serial context transitions. Compare range, low, context bytes, cursor and coefficients at buffer boundaries. CAVLC work can help only where the stream selects it.

Move invariant progressive-mode choices to slice or row setup where possible. Measure cache writes that entropy, reconstruction and filtering subsequently rebuild. Retain authoritative motion vectors, occupancy, neighbor availability and reference identity. Compare spatial and temporal direct cases separately.

Measure [AAC](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/aac/aacdec_dsp_template.c), windowing, resampling, mixing, PCM packing, allocations and submission independently. Test compatible copy elimination or SSE1 float operations only if measured costs justify it. Preserve packet ownership, padding, clipping and channel order. Inspect PCM, waveform progress, mixer loss and APU counters together. Inserted silence can hide behind continuous device submission. Separate a wait before decode from a costly decode. Keep the [LAN interruptions](BETA2-CANDIDATE.md) independent of codec claims.

### A bounded NV2A experiment

Shen, Gao, Li, Shum and Zhang's [generic GPU study](https://doi.org/10.1109/TCSVT.2005.846440) describes a period CPU/GPU pipeline. The [author abstract](https://www.microsoft.com/en-us/research/publication/accelerate-video-decoding-with-generic-gpu/) does not establish this film, codec or audio target. Review the full paper before applying the design. The [earlier Xbox chroma trial](xodk/tests/h264/README.md) found 55,480 wrong samples across 7,200 predictions and about 520 ms of synchronous readback. Require three independent gates.

1. Compare integer copies, all 65,536 byte-pair averages, 64 chroma phases, signed luma interpolation and clipping against software. Stop a candidate on the **first** wrong sample or unrepresentable intermediate.
2. Batch descriptors in offscreen targets. Include CPU preparation, cache visibility, GPU completion and fence waits. Compare identical areas and alignments with MMX. Avoid per-block readback and illegal simultaneous source/destination use. Stop if net time fails to improve.
3. Prove correct unfiltered neighbors for intra, filtered references for subsequent pictures and safe surface lifetimes across B-picture reorder. Whole-frame deferral of inter work can break mixed frames. Reject incorrect ordering, unbounded memory or synchronization stalls. Keep CPU-only evidence even if a hybrid works.

## Evidence and review

Use [#114](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/114), the [acceptance rules](NON-FUNCTIONAL-REQUIREMENTS.md) and the [hardware queue](HARDWARE-QUEUE.md). One operator controls the console. Use host and xemu for screening. Reserve repeated full films, matrices and extended runs for explicitly authorized overnight windows. Preserve the personal installation and rollback.

- Validate extreme values, guard regions, alignment, signed rounding, edge emulation, fields, slice boundaries, unsupported cases and malformed/truncated inputs. Run relevant FFmpeg FATE checks, guarded i686 replay and frame/reference comparisons. Any sample mismatch rejects the decoder change.
- Change one variable per series. Alternate controls and candidates in ABBA or BAAB blocks. Aim for three matched pairs for promising results. Report median, p95, p99, worst interval and cumulative delay alongside memory and observer overhead. Retain losses. Historical planning thresholds of 0.3M clocks per picture for medium effort and 0.7M for major work are triage suggestions only. A small change that prevents a repeatable stall merits review.
- Require all source pictures in order at real speed, expected alternating two/three refresh holds against actual scanout, uninterrupted stereo, no missing mixer samples or APU starvation and calibrated absolute A/V error within 50 ms including drift. Check capture gaps and static scenes independently. Mark unresolved intervals unverified. Clean HDMI and internal diagnostics provide different evidence.
- Aim for three complete runs per identical condition. Check seek in both directions, pause, Stop, natural EOF, reopen, memory recovery and dashboard return. Repeat Baseline and MPEG-4 Part 2 controls. If the goal remains out of reach, report the limiting window, measured ceiling and next falsifiable question.

For each run keep a sanitized record with these fields and a link to its fixture, attribution and outcome. Leave unavailable quantities empty.

```csv
run_id,build_sha256,git_commit,ffmpeg_object_sha256,sdk,clock_hz,kernel,filter_policy,media_sha256,range_start,range_end_exclusive,pitch_y,pitch_uv,layout_id,route,packet_count,decoded_count,present_count,wall_ms,busy_ms,video_decode_ms,aac_ms,demux_wait_ms,draw_ms,filter_strength_ms,filter_pixel_ms,hard_deficit_ms,min_free_bytes,mixer_missing_frames,apu_underruns,late_holds,av_abs_error_ms,pixel_hash_ok,notes
```

## Research leads and attribution

The following are leads from the supplied report. Pin exact revisions and review file-level credits and licenses before reuse. Credit original kernel authors independently of the maintainers who later removed code. Keep external claims separate from Xbox observations.

- **Decoder algorithms.** Compare [ITU-T H.264](https://www.itu.int/rec/T-REC-H.264), [Lou et al. on deblocking](https://doi.org/10.1109/TCSVT.2009.2020262), [OpenH264 boundary strength](https://github.com/cisco/openh264/blob/master/codec/decoder/core/src/deblocking.cpp), [Marpe et al. on CABAC](https://iphome.hhi.de/marpe/download/cabac_ieee03.pdf) and [Storsjö's i386 fix](https://github.com/FFmpeg/FFmpeg/commit/f1dba9e4988e78738ad9065e4639b82b8355774a). Treat x264 as an encoder reference. Preserve the applicable FFmpeg, Libav and macro-file notices.
- **Memory and scheduling.** Consult [Intel's period manual](https://download.intel.com/design/PentiumII/manuals/24512701.pdf), [Fog's tables](https://www.agner.org/optimize/), [Chen's thesis](https://www.cs.princeton.edu/techreports/2003/675.pdf), [Yoon and Chae](https://doi.org/10.1093/ietisy/e91.d.12.2902) and [Chao and Lin](https://doi.org/10.1145/1878961.1878967). MPEG-2, DSP, scratchpad and desktop measurements do not predict Xbox AVC throughput.
- **Architecture and players.** Compare [NV2A arithmetic](https://xboxdevwiki.net/NV2A/Pixel_Combiner), [register combiners](https://registry.khronos.org/OpenGL/extensions/NV/NV_register_combiners.txt), [XBMC history](https://kodi.wiki/view/Archive:XBMC_9.04_point_release) and the [project review map](VIDEO-OPTIMIZATION-LEDGER.md#upstream-and-historical-review-map). Distinguish shared libavcodec code in MPlayer or VLC from independent algorithms. CoreAVC is a historical black-box lead only. Verify actual decoder settings and output for any comparison.
