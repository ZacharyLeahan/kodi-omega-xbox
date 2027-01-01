# Fenced surface retirement on the physical console

Regular 128 MiB Xbox with OXOS off. Two [isolated Release diagnostics](README.md) change the lifetime of inactive readers. The selected set and active picture remain referenced. Require the SDK fence to be complete before releasing a reader, keep CPU upload fallback and preserve final drain. The [control](physical/runs.csv) is `02754067` and retirement `f8c2a4c8`. Use the identical [High chart](../fixtures.csv) and [Bunny Q3 file](../vlc/inputs.csv) locally. Match the queue and bank size. Start at zero. First wait through chart EOF, then run Bunny for about 25 s, send physical S3 B and wait for idle. Both completed both operations. Preserve the [whole-run bank counts](physical/bank.csv) and [visible intervals](physical/windows.csv) separately.

## Where retirement helps

The [matched Bunny sample](physical/opening.csv) covers the first 600 intervals through PTS 20 s, with 17 pictures allowed and 13 physical bank slots. It includes every timestamp. Exclude the final partial second before controller Stop.

| Mode | Draw time for 600 pictures | Draws over 2 ms | Whole-console busy | Two-refresh holds |
| --- | ---: | ---: | ---: | ---: |
| Keep readers until reuse | 992.722 ms | 147 | 76.69% | 599/600 |
| Retire inactive readers | 594.436 ms | 72 | 71.72% | 600/600 |

Draw time fell 40.1%. Draws over 2 ms are a timing inference. For each complete trial their total matched the exact CPU upload counter. The full 762 and 757 pictures respectively needed 189 and 92 copies. All came from pictures outside the bank, with zero busy-set or unexplained cases. Mixer and APU counters stayed clean. Do not attribute every CPU point to the 398 ms draw saving. Time includes preemption and saving a copy can also avoid a decoder allocation. The original hard LAN windows had no slow group, so a similar saving there is unlikely.

## Where retirement does little

At 19 pictures of lead and 13 slots the 720p24 H.264 High chart used 12 versus 8 copies. The two complete 480-picture runs reached 22.44 and 22.61 fps and missed 1,451 and 1,323 ms of mixer audio. Holds of at least 100 ms went from one to two. Neither qualifies. The much larger reduction in copies seen in the [xemu study](README.md) used a different queue depth.

## Reproduction

From this folder run `python -B report.py leaseAc.bin leaseBc.bin leaseAb.bin leaseBb.bin`. The bank CSV takes each result without the timing_inference_only object and uses the trace stem as name. Run `python -B opening.py OUT.csv leaseAb.bin leaseBb.bin` to require the same first 601 timestamps and compare their 600 intervals. Rebuild the run and window tables with [takes.py](../meter/takes.py). Suffix c is the chart, b is Bunny. Preserve the receipt and image hashes when comparing variants. This experiment needs full-movie repetitions, picture checks, pause redraws and seek stress before integration.
