# XODK profiler candidate • optional periodic heap sampling

Local evidence only, 31 December 2026. No upstream issue or PR filed.

**The periodic heap counter costs about 25 ms of the main thread in this title.** This diagnostic can introduce the very hitch a developer is investigating. On a 128 MiB original Xbox running OXOS `0.6.11-BETA+kfd`, it consumes about 62% of one 25 fps frame budget once every 60 recorder frames. The average of ~0.41 ms per frame hides that spike. Recorder frames count swaps, which can differ from source frames.

## Controlled check

Same native 1280×720p25 YouTube stream, 500 Hz sampling, cache counters, same packet PTS and sizes in the comparison window. The experimental XBE suppresses the periodic `mallinfo()` call. Each capture retained two explicit memory snapshots.

| Metric | Standard recorder | Periodic scan suppressed |
|---|---:|---:|
| Capture | ox25cache | ox25light |
| Periodic heap counters | 5 | 0 |
| Samples in internal_mallinfo | 37 | 0 |
| Main thread ms at intervals ending 122, 182, 242 | 32.39, 32.30, 32.24 | 7.57, 7.63, 7.57 |
| Other fully covered intervals, median main ms | 7.94 | 7.99 |
| Draws 170 through 330, elapsed ms | 8,080 | 7,971 |
| Draw throughput over those 160 intervals | 19.80 fps | 20.07 fps |

The profiled intervals show **24.72 ms lower mean main-thread residency** at the expected cadence. In the standard capture the three fully observed calls measured 24.76, 24.73 and 24.69 ms. The recorder writes “free memory” just before the scan and “heap used” just after it. Intersect these same-thread, same-frame timestamps with the thread switches, excluding preemption and any incomplete windows. The two earlier calls precede switch coverage. Every captured heap leaf in these windows has `EndFrameNow` on the recovered stack.

The five-run control in [matched.csv](matched.csv) includes the same instrumented title with recording off, which took 7,126 ms or 22.45 fps for the same draws. The test isolates a source of diagnostic jitter. Single runs with different binaries, scheduling and network traffic cannot establish a release speedup. Elapsed draw intervals also include decoder execution. Only the measured main-thread component is attributable to the scan here.

Four prior captures covering YouTube 480p and 720p and local MPEG-2 produced 30 brackets, 19 with complete switch histories, averaging 24.99 ms with a 24.64–25.27 ms range. All 230 sampled heap leaves had this parent. See [heap-brackets.csv](heap-brackets.csv), [periodic.csv](periodic.csv), [standard identity](ox25cache/summary.json) and [experimental identity](ox25light/summary.json).

## Upstream scope

The implementation lives in the title-side SDK. See [XODK v0.1.16 EndFrameNow](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/profile/profile.cpp#L1184-L1189), [the original recorder](https://github.com/kooscode/xodk/blob/4e2d78b872b58755165bed107abeeee064c80333/src/profile/profile.cpp#L447-L450) and [the inspected development revision](https://github.com/kooscode/xodk/blob/c5199f9ac0d7216e5275cc140d03e657b8495ab5/src/profile/profile.cpp#L1184-L1189). Credit to Koos and XODK contributors for the recorder and OXOS tooling. The source already acknowledges heap walk cost. This case quantifies its peak and isolation.

Reviewed all 18 open and closed entries returned by GitHub on 31 December, including ten issues and eight PRs, plus issue and review comments. [PR 16](https://github.com/kooscode/xodk/pull/16) introduced profiling in the release. [PR 8](https://github.com/kooscode/xodk/pull/8) concerns adjacent allocations in munmap. No duplicate found for optional periodic heap sampling. The separate host report problem with a single snapshot has a different cause.

**Proposed change** — Add an opt-out capture option such as `--no-heap-scan` backed by a capability-checked recorder bit. Preserve the default behavior. Keep per-frame available memory, explicit snapshots and allocation tracking independent. Omit the suppressed heap series and mark it disabled in the report. Warn clearly when an older recorder cannot honor that request.

**Acceptance** — Repeat with the same binary toggled at capture time and fixed local media after warm-up. Check switch coverage, 60-marker outliers, stack attribution, snapshot accuracy, report behavior for missing data and compatibility in both directions. Report draw timing and audio gaps separately. A release build with profiling inactive should see no behavioral change.

**Independent diagnostic caveat** — In ox25stalls, PARTIAL_RAT_STALLS per 100 cycles was 0.031 before, 4.059 during and 0.028 after 500 Hz sampling, measured with frame counters excluding transition windows. See [pmc-sampler.csv](pmc-sampler.csv). This is evidence of observer interference. A separate test varying sample rate on a fixed workload would help locate the cost before proposing any further SDK or kernel change.
