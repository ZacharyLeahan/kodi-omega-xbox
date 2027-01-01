# XODK candidate · reclaim compacted unwind padding

The xemu guest kernel charged **364 unnecessary 4 KiB image pages** to this title. Narrowing two preloaded metadata ranges reclaimed **1,490,944 bytes**. The executable remained the same length. All code and section payloads, including all live exception data, were identical. This is a packaging and RAM result. It does not measure CPU throughput or prove playback on a physical Xbox.

## Scope and attribution

XODK's [unwind compactor](https://github.com/kooscode/xodk/blob/c5199f9ac0d7216e5275cc140d03e657b8495ab5/tools/compact_unwind_tables.py#L8-L21) removes dead unwind data and leaves later sections at fixed addresses. The [cxbe converter](https://github.com/kooscode/xodk/blob/c5199f9ac0d7216e5275cc140d03e657b8495ab5/tools/cxbe/Xbe.cpp#L425-L469) marks sections for preload. For each non-final PE section it calculates the virtual length from the next section's address. Long aligned gaps created by compaction are therefore charged to the title again. Both source files in the local 0.1.16-BETA toolchain matched these public dev-main files after line-ending normalization.

A read-only check covered all 18 public issues and pull requests through #18, including bodies, 20 discussion comments, zero inline review comments and the one review on eight PRs. No existing report matched this problem. [PR #14](https://github.com/kooscode/xodk/pull/14) also touches cxbe for reproducible timestamps. [PR #9](https://github.com/kooscode/xodk/pull/9) concerns storage memory units. No submission was made.

## Paired test

The test used a fixed-base Omega diagnostic with lifecycle markers, the guarded SD and Stop patches and the normal movie queues. The probe read the guest kernel's MM_STATISTICS immediately after setting the display geometry. It captured each snapshot before writing any of its fields to disk. Two calls occurred during setup. Both returned status zero. The disposable guest started from the same isolated disk template each time with the same title-limit flag, startup inputs and local synthetic media. See [section sizes](sections.csv), [kernel readings](memory.csv), [title and original log hashes](guests.csv), [lifecycle markers](lifecycle.csv) and [playback controls](tests.csv).

| Section | Virtual size in compacted PE | Original XBE | Trial XBE | Pages reclaimed |
|---|---:|---:|---:|---:|
| .eh_fram | 1,743,948 | 3,006,464 | 1,744,896 | 308 |
| .gcc_exc | 625,540 | 856,064 | 626,688 | 56 |

The PE size of .eh_fram includes a four-byte zero terminator beyond the last nonzero XBE payload. Both trial lengths round up the larger of PE virtual size, PE raw size and XBE raw size to a whole page. Each affected section is preloaded, read-only and page-aligned. Both end before the next section. The image reservation remains 27,181,064 bytes and the file length 22,888,448 bytes. Only the four-byte virtual-length fields at file offsets 1,072 and 1,128 differ. Undoing those writes and comparing every byte restores the original.

| Guest | Setup call | Image pages before → after | Free pages before → after | VM committed bytes before → after | VM reserved bytes, both |
|---|---:|---:|---:|---:|---:|
| 64 MiB | 1 | 6,637 → 6,273 | 8,698 → 9,062 | 29,679,616 → 28,188,672 | 29,679,616 |
| 64 MiB | 2 | 6,637 → 6,273 | 7,141 → 7,505 | 29,995,008 → 28,504,064 | 29,995,008 |
| 128 MiB | 1 | 6,637 → 6,273 | 25,050 → 25,414 | 29,679,616 → 28,188,672 | 29,679,616 |
| 128 MiB | 2 | 6,637 → 6,273 | 22,697 → 23,061 | 29,995,008 → 28,504,064 | 29,995,008 |

On the 64 MiB pair, the Home sample rose from 12,000 to 13,456 KiB. The first 720p24 Part 2 playback attempt still returned decoder error -12 in each build. The subsequent 480p24 Baseline run completed with empty queues in both. Its minimum host sample rose from 4,404 to 5,476 KiB. The difference in control-time samples includes other allocations. The kernel image-page difference is the direct measurement.

On 128 MiB both titles passed all five local controls. In order these were 720p24 Part 2 Stop, 480p24 Baseline EOF, 720p24 High Stop, 720p30 Baseline Stop and 720p24 MPEG-2 Stop. The MP4 seeks drew 9,000 ms first. Both guests ended on Home. The Home samples were 67,692 and 69,084 KiB. Each setup snapshot in all four guests reported the same 16 cache pages, 5 pool pages and 195 stack pages. The precise 364-page image delta replicated independently of the Home samples.

## Independent exception test

A second executable pair on 64 MiB used tighter local queues, diagnostic packet samples and a cross-translation-unit exception test. The [caller](kit/unwind-caller.patch) runs after each kernel snapshot. The [separately compiled helper](kit/unwind-probe.cpp) throws the display height from a non-inlined function. An inner destructor increments a counter, a typed catch checks that it ran, adds ten and rethrows, then an outer destructor increments it again. The caller catches the rethrown integer. A marker with values 12 and 480 verifies the sequence for this mode. The [lifecycle records](lifecycle.csv) show both values twice on each guest in unwind64 and recover64, entries 7 and 14. The [second pair](throw-sections.csv) again saved exactly 364 committed pages on both snapshots with identical reservation. This is one cross-file unwind, cleanup and rethrow path. Other exception types, compiler modes and boundary layouts still require testing.

Both titles passed the same controls. Per-packet sampled free KiB changed as follows. The guest's workload and allocator state can vary at these later points, so these values are secondary to the kernel measurements.

| Input and control | Standard preload | Shorter preload |
|---|---:|---:|
| Part 2 720p24 Stop | 640 | 2,120 |
| H.264 Baseline 720p30 Stop | 672 | 2,088 |
| Part 2 720p24 EOF | 464 | 1,704 |
| H.264 Baseline 480p24 EOF | 7,608 | 8,632 |

All four manual seeks drew 9,000 ms first. Each natural completion reported 480 decoded and 480 drawn, zero late or overflow discards and empty queues. These are internal counts, without verification of real scanout or audio continuity. Both builds passed, so the tests do not attribute playable resolution to the metadata change alone.

## Reproduce privately

The comparison helper accepts only pinned pairs of this project’s own laboratory binaries. It creates new files and refuses to replace existing outputs. The unstripped diagnostic for symbol analysis has SHA-256 `9ddb21d98ca4a6e91406936b3e65bad7c5aa00d5d172343a124eef2fa1fc51e7`. After strip the PE is `a587249e1af5621e3195d071b8ca244dfc6b85cb4cc6f479f1e07e0ea7cfbf41`. Full XBE hashes are in the guest manifest. Binaries, guest files and local paths are deliberately excluded. The [diagnostic-only snapshot patch](kit/mm-snapshot.patch) shows the exact measurement point. It requires the lifecycle build's Life.h and must be applied after the SD graphics patch.

```sh
python kit/compare_image.py guardProofSD.xbe guardProofSD-strip.exe trial.xbe trial.csv
python kit/inspect_tables.py llvm-nm guardProofSD.exe trial-tables.csv
```

For a fresh source reproduction, build a title with XODK's existing compact-unwind step and large amounts of eliminated C++ code. Record both the stripped PE's VirtualSize and each corresponding XBE preload extent. Reproduce the two-size comparison above in a disposable converter build. Run each title on a fresh guest and capture the kernel statistics with the same initial conditions. Include recovery paths that throw and catch exceptions, including destructor cleanup, across translation units.

## Proposed SDK scope

Keep the change in the converter. For confirmed compacted metadata only, use the page-rounded live extent when all inputs are valid, aligned and within the original span. Preserve section addresses, raw content, the image reservation, metadata terminators, TLS, reference counts and all writable zero-initialized space. Fall back to present behavior for inserted files, unknown or overlapping layouts, shared boundary pages and any ambiguous extent. A page-rounding overflow or a PE virtual length larger than the gap must fail validation. Do not derive every section length from the last nonzero byte. For example, this title's .data is 19,380 bytes on disk but requires 2,824,908 virtual bytes before alignment.

Require fixtures with empty sections, BSS, a terminator crossing a page boundary, unmodified unwind metadata, inserted files and shared pages. Compare raw section digests and fixed addresses. Verify fresh guest and physical-kernel counters and exception behavior before enabling it by default. Neither a smaller disk file nor a lower Home sample alone establishes a change in committed pages.
