# Bounded LAN movie reader experiments

The inputs are the paired HTTP files from Omega's uSmooth staging tree, XODK 0.1.16 BETA and the i686 Release Ninja graph. This is a local experiment for the upgraded 128 MiB Xbox. It changes only the private worker in an isolated copy of XboxHttpFile.cpp. No app default, SDK, decoder, header, link flags, dashboard, HTTP server or media file needs to change.

## Reproduce

Use Python 3.11 or later. Run these commands from this kit directory. STAGE points to a pristine uSmooth tree, NOT the app checkout. WORK is a new disposable directory. LLVM points to the directory containing the XODK Clang and LLVM tools. NINJA is the paired build.ninja file. REFERENCE is the original 2 MiB XboxHttpFile.cpp object from the matching Release response file.

~~~sh
python -B host.py "$STAGE" "$WORK/host" --repeat 2
python -B coff.py --stage "$STAGE" --out "$WORK/coff" --ninja "$NINJA" \
  --llvm "$LLVM" --reference "$REFERENCE"
~~~

Both commands support --modes followed by any subset of control drain batch spare pulse and --mib followed by 2, 12 or 20. The host compiler defaults to g++ with C++17 and threads. Keep assertions enabled. The object builder uses the configured i686 Pentium III Release flags and checks the normalized source and header hashes, 104-byte class size and non-nested class exports. With control2 enabled it also compares the full ordered executable section bytes with the reference. The manifest reports input and object hashes. COFF timestamps and paths can vary.

To rebuild via the original application staging flow, make a fresh disposable copy of the unmodified HTTP pair under WORK/tree/xbmc/filesystem, then run one alternative command.

~~~sh
python -B apply.py "$WORK/tree" batch --mib 12
~~~

The transform rejects unrecognized sources and a second application. For a staging flow that already runs netbuf.py, call apply.py with the default 2 MiB first, then run the normal Netbuf or NetbufHuge transform once. Avoid combining --mib 12 or --mib 20 with netbuf.py.

For an isolated object A/B, replace the one XboxHttpFile.cpp object in a COPY of the original Release link response. Never append both. Require the same read-ahead header in FileFactory.cpp and the other readers. After linking use the existing check in xodk/tests/playback/lifecycle.

~~~sh
python -B verify_http_abi.py "$PE" --xbe "$XBE" --expect read-ahead --objdump "$OBJDUMP"
~~~

## Candidates

| Mode | Scheduling and transport |
| --- | --- |
| control | Original above-normal producer with MSG_DONTWAIT, poll and notification on every receive and consume |
| drain | Normal priority. Wait for one segment with a short bounded recv, then let lwIP drain queued bytes. Notify on empty-to-readable and wake a full producer once at 128 KiB free |
| batch | Add a 2 ms sleep after an underfilled receive only while at least 128 KiB ahead. The consumer can take all published bytes immediately |
| spare | Add low producer priority after 512 KiB, normal again below 128 KiB. This can starve the producer on a busy console and is a separate control |
| pulse | Use batch and two XODK processor counters. A roughly 98% busy sample limits refill to 64 KiB every 128 ms or more, subject to consumer progress. Remove the cap at roughly 94% busy or a stale sample. At or below 256 KiB refill without the cap until reaching 768 KiB |

Start with control2 and batch2 on identical source intervals. If batch improves timing, drain2 separates socket and wake changes from deliberate coalescing. Compare pulse12 to batch12 and control12 only with the same source and seek. Prefer those to spare on a single busy core until an actual timing run justifies lower priority. The 20 MiB tier is a higher-memory experiment only. The queue size is set from remaining RAM in XboxMP4 so inspect LIMIT, PRE, HIGH, MAXQUEUED and KIBMIN alongside delivery, CPU, scanout time and mixer deficits. Larger buffers can displace decoded pictures.

## Boundaries

- The original private IPv4 literal and .mp4 or .mpg gate, minimum 96 MiB total RAM, more than 8 MiB available and at least 128 KiB left remain in place. Small requests and probes still avoid the worker. The larger tiers request 12 or 20 MiB only with over 64 MiB left and over 25 or 33 MiB free respectively. The choice is reevaluated on reconnect. An actual allocation or launch failure follows the existing synchronous fallback.
- The worker is the sole receiver. It sets SO_RCVTIMEO only after launching and only on its own descriptor. A refused timeout retains MSG_DONTWAIT and bounded polling. A quiet connection retries until the eight-second idle limit with 32 ms cancellation points. The parent joins before closing the descriptor. No MSG_WAITALL, peer shutdown, extra sockets, work on resolver URLs, skipped byte validation or premature response truncation.
- Read and Seek remain serialized in the caller. Forward skips may use only published bytes. Reconnects request the exact consumer position and retain all response validation. One byte followed by silence must still be returned promptly. A silent peer can still stall the synchronous caller within its original read timeout.
- The batching intuition comes from XODK src/network/socket_api/socket_functions.cpp, src/network/lwip_port and lwIP src/api/sockets.c. lwip_recv_tcp waits once and drains queued pbufs before one netconn_tcp_recvd update. At 100 Mbit/s, 2 ms corresponds to at most 25,000 wire bytes before overhead, less than the 32 KiB target and the 64,440-byte advertised receive window. Scheduling delays can be longer. Packet checksums, driver work, the mailbox and per-packet TCP handling remain.
- The fixture uses the actual transformed HTTP source, a mock URL, IFile base and socket API, observed condition variables, thread/allocation failure injection and a synthetic packet clock. It checks byte equality across wraps, timely short reads, interrupted reads, socket-option failure, truncated transfers and resets, retry position, rejected range, in-buffer and far seeks, launch guards, memory pressure, cancellation and joining before descriptor reuse. Pulse adds wraparound of CPU ticks, urgency, pause recovery and idle refill. Each virtual packet model receives a 1 MiB stream at a 1,432-byte packet every 120 or 340 microseconds. Notifications count calls, not context switches. Host thread interleaving can vary. This is a correctness and call-count fixture, not a CPU benchmark.
- These files and inserted fragments are GPL-2.0-or-later, matching Omega's XboxHttpFile.cpp and the existing lab read-ahead test. The tier selection is the existing Netbuf policy. The implementation uses the public XODK API. No XODK or lwIP code is redistributed here.
