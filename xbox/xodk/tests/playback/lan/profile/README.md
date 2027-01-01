# Price of instrumentation on a saturated wired movie

Physical 128 MiB Xbox. Same `f9ca3be1` XBE, same Q3 Bunny input and [tail seek](../checksum/physical/README.md). Code was built with XODK 0.1.16-BETA and matched unstripped symbols. OXOS 0.6.11-BETA was launched temporarily. The regular kernel and installed title hash were verified after reboot. All [570-picture intervals](windows.csv) are complete, with no PTS or delivery errors. The CPU was saturated throughout. [Image and trace digests, queue, memory and mixer results](runs.csv).

| Test | Limit | 586–605 s fps | Compared with preceding 17-slot control | Missing mixer sound, entire run |
| --- | ---: | ---: | ---: | ---: |
| Regular, gconfirm | 17 | 25.440 | — | 3.392 s |
| OXOS idle sampler | 17 | 24.902 | −2.12% | 3.925 s |
| OXOS 7 s capture | 17 | 23.692 | −4.86% | 5.056 s |
| OXOS 12 s capture | 18 | 23.021 | different queue depth | 5.781 s |

The table measures the impact of the entire diagnostic session on one interval including setup and transfer. OXOS can also change the NIC path. The short sample reduced the run's observed minimum to 12.34 MiB. Seven overruns appeared in that session, which includes the seek. All 570 interval pictures remained accounted for. Never apply the percentages as a universal correction. See [ordinary versus instrumented Release](../../release/ordinary.md) for a separate capped local workload.

## Attribution

Use XODK CPU capture at 500 Hz with cache counters, 48 stack words and 20 extra scan words. Start the 7 s capture 12 s after seeking to 91% near 577.455 s. A first 12 s attempt at +10 s had one dropped sample (profile `ece71f967b6688268f3e972cf980d81b4bad81395ddfeb7941c5120204f2cedb`). Keep its independent display trace as a perturbation control. Reject the sampled profile for attribution. The shorter trace had no overwritten events or dropped sample records. The sampler reported six missed ticks.

Reproduce [counter totals](events.csv) from this folder with `python -B ../checksum/cache_profile.py OUT.csv EARLIER-DISK.xprof SHORT-LAN.xprof`. The first row is the [earlier local profile](../../vlc/README.md) with different code and duration. Never treat these rows as a controlled before/after. Count 32-byte lines filled between first and last CPU timestamps. These event rates measure cache traffic during sampling, not bus saturation, latency, or per-function misses.

* The LAN trace shows 830 samples in xbox_inter_block plus 96 in mpeg4_decode_block (26.37% of 3,511), 497 in ff_simple_idct_add_mmx (14.16%), and 98 in ff_clear_blocks_sse. The coefficient experiment still has substantial work even after replacing sign and dequantization operations.
* memcpy has 213 leaf samples, 6.07%. Caller hints suggest 97 from HTTP ring reads, 47 from AVIO and 46 from socket copies. These are sampled return-address hints. Avoid claiming all copies can be removed or double-counting those 190 within the 213. Borrow only while ownership, cancellation, bounded reads and seek invalidation remain explicit.
* The checksum had one leaf sample. Sampling only this driver configuration does not support a general SDK speed claim. The [unprofiled control](../checksum/physical/README.md) remains the more relevant effect size.
