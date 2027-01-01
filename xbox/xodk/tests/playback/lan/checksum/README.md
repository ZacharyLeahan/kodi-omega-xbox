# Xbox LAN receive checksum trial

Optional, isolated i686 objects for the 128 MiB original Xbox and XODK v0.1.16-BETA. The only change in the trial is the implementation of the lwIP Internet checksum. All checks remain enabled. A trial affects both receive and transmit and all users of this lwIP checksum object, including other applications within the same title. Host checks passed. Physical throughput, playing a movie, and the stability of network services all require separate evidence.

## Reproduce offline

Use Windows with 32-bit PE execution support, Python 3.11 or later, the LLVM 21.1.8 tools for XODK, the unmodified v0.1.16-BETA Windows SDK and the [matching SDK source](https://github.com/kooscode/xodk/tree/95f3df3fa0dda94e9c685883062b5909cacb977c) including its [lwIP submodule](https://github.com/kooscode/lwip). From this folder in PowerShell, set LLVM_BIN to the directory containing clang.exe, XODK_SDK to the directory containing lib/libxodk.a, XODK_SOURCE to the matching source root and TRIAL to a new empty path outside these trees and this folder. The path must not yet exist.

~~~powershell
python -B build.py --llvm "$env:LLVM_BIN" --sdk "$env:XODK_SDK" --source "$env:XODK_SOURCE" --out "$env:TRIAL"
python -B test_profile.py
~~~

The build verifies LF-normalized sources in source.sha256, the SDK archive and its inet_chksum.c.o member by SHA-256. Rebuilding the control must produce the same instructions and relocations as the shipped object. Each replacement has the same nine exports and one import, lwip_htons. Retain manifest.json with the test results and compiled identities. Target DWARF, paths and timestamps can change the raw object hash. Compare the recorded disassembly hash too.

Make a disposable copy of the matching Release link response. Add **one** absolute path to hint.o, bare.o or ref3.o before the first libxodk.a. Keep every SDK library in place and use a fresh output PE, map and XBE. Link normally, with neither whole-archive for the SDK nor force-multiple. Revert by removing that object. Verify the final unstripped PE before conversion, setting TITLE_PE to its path. Use stock with no extra object.

~~~powershell
python -B inspect_pe.py "$env:TITLE_PE" --mode hint --objdump "$env:LLVM_BIN/llvm-objdump.exe"
~~~

* **hint** uses aligned little-endian ADD/ADC in 32-byte groups and SSE1 PREFETCHT0 four 32-byte lines ahead. Try this one first.
* **bare** uses the same arithmetic without prefetch. This isolates the hint if the first trial helps or behaves differently between kernels.
* **ref3** selects lwIP's existing algorithm 3 as a maintenance-cost control.
* **stock** uses the supplied algorithm 2. Replacing lwip_standard_chksum alone would miss the hot loop because the compiler inlined it into inet_cksum_pseudo_base. The test relinks the entire inet_chksum.c archive member through the supported LWIP_CHKSUM hook.

The checker follows tcp_input to ip_chksum_pseudo to inet_cksum_pseudo_base, verifies dispatch into the requested loop, and checks lwip_recv_tcp to pbuf_copy_partial to memcpy. A different source or compiler may require reauditing its assumptions. Keep the PE private. The output contains symbol addresses only.

## Arithmetic and host checks

The hint and bare variants delegate small fragments under 128 bytes and odd starting addresses to algorithm 2. At address 2 modulo 4 they sum a leading word. Code then consumes 32 bytes only if at least that many remain. The hinted build requests an address 128 bytes ahead only when it is inside the same fragment. The compiler emits ordinary 32-bit reads, no MMX or XMM data registers. The fragment, its links, ownership and ordering stay unchanged.

Folding carries at 32 bits and then 16 bits is valid because 2^32 leaves remainder one modulo 65535. The initial ADD has maximum sum 0x1fffffffe. Each ADC combines its entire previous result folded by the carry bit with one further 32-bit word, keeping the same bound. ADC of zero can therefore consume the final carry with no overflow. The short tail and two 16-bit folds preserve both positive and negative zero. lwIP still owns chaining, byte parity between fragments, IP addresses, lengths, protocol fields and final complement.

The host executable links the actual candidate and public-symbol-renamed SDK object together. Each of the three trials passed 70,034 contiguous cases against both the shipped implementation and an independent byte sum. These include 20,850 cases touching protected boundaries across five patterns, lengths up to 65,535, and an alignment sweep from 0 to 31 for all lengths through 1,536. The harness also compares 2,239 four-fragment pbufs including zero lengths, odd splits, IPv4, IPv6, dispatch and partial checksums. It accepts 1,501 frames with a valid synthetic TCP checksum and rejects each after one changed bit. These are checksum tests only. No sockets or drivers are involved.

The indicative warm host median stock/candidate timestamp ratios were 3.500 for hint, 3.512 for bare and 2.471 for ref3 over 13 alternating pairs of 1,024 calls on 32 rotating 1,480-byte fragments at offset 34. These uncalibrated timestamp readings use the host CPU, synthetic data and a small resident working set. They cannot predict Xbox speed or whole-application gains.

## What the title actually does

The unmodified Gate title has SHA-256 f9ca3be1df1d5ebd76a4e07a2deb63c38a078a3c721d601050f042eb35752bed and PE c1832f27a95d3daf2bfd4c542854563d2534ce40749481dbd630c00c557d7259. Its inline checksum inner loop at 0xf11800 uses seven instructions per two bytes, 740 iterations totaling 5,180 instructions on a 1,480-byte TCP fragment. The trial processes 46 full groups, a leading word and six tail bytes at the usual 34-byte Ethernet + IPv4 offset. Fewer retired instructions in this loop alone cannot establish a playback improvement.

* The [direct driver](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/network/nic/nic.cpp) receives DMA into cached memory. The [lwIP adapter](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/network/nic/lwip_interface.cpp#L29-L69) holds one of 64 receive slots in a custom pbuf and returns it at final release. The [shared debugger path](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/network/nic/shared_card.cpp#L221-L243) first rebuilds an Ethernet header and copies the payload once. Distinguish FrameReceived from the direct NIC's RunDeferredWork on OXOS. Missing samples alone cannot prove which backend is in use.
* [lwipopts.h](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/network/lwip_port/include/lwipopts.h) routes the custom pbuf wrapper and TCPIP_MSG_INPKT through the kernel heap. The input path queues work out of dispatch context. [sys_arch.cpp](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/network/lwip_port/sys_arch.cpp) protects mailbox indices at DPC level and uses two counting semaphores. Changing this or processing the stack in a DPC introduces ordering, fairness and timer risks. Defer pool experiments until allocation cost is visible.
* The application socket receive still calls pbuf_copy_partial and the runtime's REP MOVSL copy. The 2 MiB read-ahead worker, AVIO and decoder also copy. Keep copies separated by client. Expanding the NIC descriptor ring alone did not resolve the separate exhaustion test in XODK-UPSTREAM-CANDIDATES.md. There is no change here to buffer allocation, ACK scheduling, application polling, receive credit or descriptor counts.

## Compare CPU profiles and physical results

Use matched source frames on the same console. Try the same 91% seek followed by Big Buck Bunny Q3 at 586-605 seconds, then Sintel Q3 at 838-871 seconds. Keep the kernel, 720p60 display, local vs HTTP, audio, buffering algorithm, diagnostics and movie hashes fixed within each pair. Capture a matching 12 seconds of the hot scene with OXOS at 500 Hz, 48 words, scan 20, thread switches and DCU_LINES_IN and L2_LINES_IN. A slower run covers fewer source frames in 12 seconds. Verify the overlap separately using draw timestamps. Set LOCAL_PROFILE and LAN_PROFILE to the saved files.

~~~powershell
python -B profile_rx.py "$env:LOCAL_PROFILE" "$env:LAN_PROFILE"
python -B profile_rx.py "$env:LOCAL_PROFILE" "$env:LAN_PROFILE" --json
~~~

The report counts each top frame once. Labels beginning with copy ~ use the first scanned caller as a hint. Stale stack words, inlining, omitted frames and unrelated copies can mislead. Only passive title samples are grouped by thread for attribution. Kernel work and OXOS extension samples remain separate. Switches are per thread and include all its entries within the sample window. The JSON adds sample mode and counter deltas, which span the interval before the sample and may include other code. Reject dropped samples or overwritten events. Look for inet_cksum_pseudo_base, omega_rx_payload, tcpip_thread, NIC interrupt work, pbuf_copy_partial, tcp_input, xodk_lwip_lock_core, sys_arch_mbox_fetch, sys_mbox_trypost and memp_malloc_pool or memp_free_pool.

A separate earlier local decoder profile 66db09414cd775fc18b817d555aa2a6d8659834acad61d91468ed018315aa42c replayed 6,011 samples in 12.038 s with 76,047,360 DCU and 57,117,155 L2 line events. Of 245 memcpy self samples, 141 suggested DiskAhead::Read, 65 avio_read and 28 emulated_edge_mc_8. A further 11 and one memmove are in the remaining copy category. This is a parser check on a different XBE.

In the original full Gate pairs, summing network minus local busy milliseconds over source intervals divided by interleaved sample MiB in lan/prefill/slots.csv gives 55.75 ms/MiB for Bunny, 53.50 for Sintel and 49.50 for Tears of Steel. The 586-605 s Bunny segment alone gives 46.14 during full playback and 47.54 after the seek. These include every scheduling and workload difference. The 542-566 s Bunny peak needs a saving of 3,793 ms over 88.19 MiB, about 43 ms/MiB, to fit the local budget using networking alone. The Sintel peak needs 643 ms over 130.08 MiB, about 4.94 ms/MiB. Checksum optimization has a much smaller target to clear on Sintel.

Verify profiler overhead independently. Repeat control and trial with the regular kernel without active sampling or polling. Compare busy time per matched source MiB, source duration, decoder and actual scanout counts, cadence, maximum read stalls, audio shortages, recovery, RAM, seek and network health across complete playback. Test other TCP and UDP users and HTTP controls before any adoption. Keep the original SDK until those checks justify a change.

## Attribution

The build uses the supplied lwIP inet_chksum.c by Adam Dunkels, copyright 2001-2004 Swedish Institute of Computer Science. Algorithms 2 and 3 credit Curt McDowell of Broadcom, 2005. Retain [the lwIP BSD-3-Clause terms](LICENSE-lwIP.txt) with redistributed source and binary documentation. Credit XODK contributors, Matt Borgerson, Stefan Schmidt and Ryan Wendland for the integration examined here. The separate assembly payload, test harness and scripts are original BSD-3-Clause trial code. No SDK source tree, binaries, media or console data are included.
