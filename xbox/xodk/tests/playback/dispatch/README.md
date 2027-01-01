# FFmpeg dispatch on an original Xbox

The [complete inventory](report/inventory.csv) separates three questions. Which callbacks does the linked code select on Pentium III, which calls occurred on a measured workload, and where did OXOS sample the decoder? A function's presence or suffix alone answers none of them.

## Results

* The [diagnostic](report/gate.json) and [ordinary Release](report/ordinary.json) have identical selections by name for all 369 rows. Their code addresses differ. Clang checked 357 distinct table offsets. Two further sets of six rows show MPEG-2 and forced Xvid transform choices alongside MPEG-4 Part 2 AUTO. Thirteen slots were empty for this codec, depth and chroma format.
* [Machine code](report/isa.csv) for the 356 populated rows reaches 210 integer-only paths, 16 MMX, 119 MMXEXT, 10 SSE1 and one combining SSE1 and MMXEXT. This classifies the reachable instruction set per entry, including direct branches and helpers up to the listed runtime boundaries. It does not require every invocation to take every path. SSE2 and later assembly elsewhere in an archive says nothing about dispatch.
* Both put and average use private or adapted prediction code at every H.264 luma phase for widths 16, 8 and 4. The 16 and 8 integer put entries use SSE1 without touching MMX. Other qpel cases use MMX or the SSE-era integer extensions. The 8-wide chroma path switches between integer, one-axis and two-axis operations within a single entry. The 4 and 2 paths retain the older kernels. [All 384 chroma combinations](report/chroma.csv) are separate from the 96 luma entries.
* Four H.264 weighting entries with a C suffix actually use inline MMXEXT for widths 16 and 8. Widths 4 and 2 remain scalar. The IDCT add paths and ordinary 4:2:0 deblock callbacks use wrapped MMX or MMXEXT. The luma DC dequant transform and MBAFF-specific filters remain C. Only 16×16 vertical intra prediction selects SSE. The other 51 populated intra entries are scalar.
* MPEG-4 Part 2 AUTO selects the simple MMX transforms. Narrow half-pixel entries and average operations retain substantial scalar coverage. The fast 16/8 puts include SSE1 copies and MMX interpolation. MPEG-4 quarter-pixel entries use C. The FFmpeg MPEG-2 AUTO and explicitly forced Xvid transform controls choose scalar operations. These controls do not describe Omega's separate MPEG-2 player.

## Physical evidence

The [four historical OXOS captures](report/profiles.csv) cover the same 160 packet positions from 170 through 329 of Inside the CPU, 720p25. The [packet groups](report/groups.csv) use 12,899 worker-thread samples at 500 Hz. This is Fast-mode evidence. Normal filtering requires its own measurement. The profile builds precede current chroma and quarter-pixel fusion. For example, the reachable code size of the same named 8-wide chroma put changed from 469 to 2,145 bytes. Reusing its old cost as a new measurement would mislead.

| Family | Worker samples | Share |
|---|---:|---:|
| Luma quarter-pixel | 3,215 | 24.92% |
| Chroma motion | 1,724 | 13.37% |
| CABAC labels | 1,176 | 9.12% |
| Prefetch labels | 1,054 | 8.17% |
| Weighted prediction | 583 | 4.52% |
| Edge-copy leaf | 201 | 1.56% |
| IDCT labels | 163 | 1.26% |
| Named intra prediction | 88 | 0.68% |
| Loop filtering labels | 22 | 0.17% |

The [leaf table](report/leaves.csv) retains unresolved helpers. The inventory attributes a sample only to a selected entry named by the leaf itself (1,854 samples) or its immediate caller (2,449). The remaining samples stay unassigned to specific entries. Inlined names, stalls, shared helpers and compiler layout limit precision. A family uses the original profiler grouping, with a separate intra bucket. The families and the named entries overlap. A zero for a named callback does not establish zero cost or zero calls.

The [physical RAM traces](report/traces.csv) record 115 decoded pictures each. [Eligible luma calls](report/requests.csv) total 222,381 for Big Buck Bunny at 24 fps and 317,112 for Inside the CPU at 25 fps. All 60 eligible combinations occur across the pair. The original trace records non-integer, simple, in-bounds progressive 4:2:0 requests for widths 16 and 8. It excludes edge emulation and 4-wide blocks. The 16-wide puts alone account for 127,612 and 283,039 calls. These are different windows and executables from the profiler runs.

## Independent checks and costs

[Guarded pixel replay](report/pixels.csv) invokes the XBE code in Unicorn, compares an independent scalar 6-tap and bilinear implementation, checks the entire destination buffer and guards against source writes. It covers put and average, every applicable fraction, legal 4:2:0 chroma heights for each width, and aligned and misaligned sources. All 1,984 comparisons passed. The 1,974 cases using MMX issued exactly one EMMS each. The other ten issued none. The x87 tags were empty after every return. Nine static EMMS sites in one chroma entry sit on different branches. Each tested path executes at most one.

[Host replay](report/inputs.csv) compared visible YUV SHA-256 and drained picture counts with and without counters in each mode. All 11,656 pictures matched across 12 runs. Fast explicitly disables filtering. Comparing Fast to Normal gives different output on both High inputs. The Bunny re-encode is a local proxy. Four movie cases ran for all 2,158 pictures each. The two synthetic 72-picture controls exercise MPEG-4 quarter-pixel B pictures and H.264 sub-8 partitions.

The host used 267 of the 356 populated entries by slot and 320 of 384 chroma phase combinations. The [other 89](report/uncounted.csv) include H.264 average luma width 4 and chroma width 2. Both have independent pixel tests. Blank host columns signify missing bindings or an untested variant, including MPEG-2 and Xvid. A zero means a bound callback received no calls. Counts begin when the decoder requests its first frame buffer. Differences between host C dispatch and Xbox assembly, especially the loop strength helper, can change nested call counts. Do not treat these as console call totals or timings.

The [adjacency counts](report/adjacent.csv) identify an opportunity. The local High Bunny proxy averaged 4,890 consecutive put and 739 consecutive average calls to the same 8-wide chroma slot per picture. Combining U and V can save one dispatch, one phase decision and potentially one EMMS for eligible blocks. At 733.33 MHz, even 30 cycles saved at each such pair would be about 0.23 ms per picture. Adjacent observations alone do not prove eligibility. Integer SSE copies already avoid MMX. No worker sample landed directly on EMMS. That cannot exclude state-transition or downstream stall costs.

Keep CPU state clean at public callback returns. In particular the edge case reuses a single scratch buffer and calls the edge copier between planes. Combine only validated, non-edge pairs within one private assembly block, with no intervening external or x87 code. Eliminating all wrappers and relying on picture-end cleanup would be unsafe.

## History and scope

[Upstream review](history.csv) records each removal, author, parent, path, source digest, line delta and upstream links. Each changed hunk was checked against its exact parent blob across 41 files in twelve revisions. The table's historical column describes applicable old families, including those that survived an earlier series. A blank removal column means no specific retirement in the reviewed series was assigned to that row. Family descriptions are conditional on the original configure options, CPU checks and bit-exact flags.

* [Quarter-pixel history](https://github.com/FFmpeg/FFmpeg/commit/4011a76494a5ff6844312813bc753aae8e54c2f0) distinguishes the early 16/8 loss from a [later cleanup](https://github.com/FFmpeg/FFmpeg/commit/c7161befb4ae7d0f40e35676f52507e7de1c8b01). See also [chroma](https://github.com/FFmpeg/FFmpeg/commit/b03b45cf22184bd2a94ac7b7fdea8eb8f1620d83) and [the later IDCT conversion](https://github.com/FFmpeg/FFmpeg/commit/a497ab4d071ba64be947cb99e4e2cfae3930a439).
* The video DSP removal discarded an SSE edge implementation and an AMD-specific prefetch. Pentium III already selects MMXEXT prefetch. The HPEL parent contains conditional approximate interpolation. Do not restore that shortcut as a bit-exact path. The HEVC change concerns DC-only 8×8 processing and has no effect on this target.
* [The old EMMS boundaries](https://github.com/FFmpeg/FFmpeg/commit/2a07ec503a5313c10bd0f76101a5808c8df7ee23) included a callback and picture cleanup. The [current experiment](../../../player/pentium3-trial/README.md) keeps the modern parser and its own callback boundaries. Retain the original FFmpeg LGPL, x86inc ISC and other upstream notices with any adapted material. This kit distributes only analysis, source and counters.

[Reproduction instructions](RUN.md) include exact commands and the distinction between emulated initialization, host controls and physical observations.
