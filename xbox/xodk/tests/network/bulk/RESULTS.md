# Ethernet transfer investigation · January 1, 2027

[Beta 2 evidence](../../../../BETA2-CANDIDATE.md) · [XODK proposal](../../../../XODK-UPSTREAM-CANDIDATES.md#transmit-descriptor-ownership)

The test titles, driver option and probes in this record are specific to local `release/beta2-candidate`. The driver is derived from [XODK](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/network/nic/nic.cpp) and credits Stefan Schmidt, Ryan Wendland and XODK contributors under MIT. In host simulation a completion injected at the vulnerable publication point retired 864/864 early without the guard and 0/864 with it. These forced schedules establish reachability, not a probability. The measured console tests below used natural interrupts.

Original 733 MHz Xbox, 128 MiB, normal kernel, wired console and Windows host on Wi-Fi. No playback started. The [journal](../../../../PLAYBACK-JOURNAL.md) records the uninstrumented outage. The 607,868,280-byte reference file is [Big Buck Bunny Q3](../../playback/movies/verified.csv), SHA-256 `50059822588ea4d44d867676d9e1d976f9471f76954a8c926a6d6f811dd11beb`. This test measures hash-verified passive FTP data transfers and service recovery. It is independent of movie throughput.

## Matched Omega controls

XODK 0.1.16-BETA, LLVM 21.1.8, HD Release with a temporary diagnostic driver and a low-rate sampler. Same application and order. Download, upload with immediate readback, two more downloads. Close connections and verify new FTP and HTTP requests after each pass. Each download and upload digest matched. No forced interrupt on the console.

| NIC | Download seconds in order | Upload seconds | Sampled descriptors sent | In publication window / premature |
| --- | --- | ---: | ---: | ---: |
| Observer | 57.401, 57.592, 57.593, 57.856 | 99.523 | 1,916,347 | 3 / 3 |
| Same observer plus TX exclusion | 58.273, 60.127, 59.808, 57.392 | 117.672 | 1,913,040 | 0 / 0 |

The observer detected premature retirement at 254558, 282882 and 284901 ms in the third download. The producer still saw VALID set on return. No link changes, RX exhaustion, descriptor errors or reserve timeouts were counted in either series. Unshared NIC. Neither series lost service. These single sequences have variable transfer rates and different timings from the clean image. They establish a real driver race and a candidate remedy. They cannot establish the sole cause of the earlier outage or a throughput improvement.

| Image | SHA-256 |
| --- | --- |
| Observer | `723e60e0dad4ab87e8d75959bd6102a3fc26cffb2dd401f654785c385650ceda` |
| TX only | `df5d2917df0590c967eba55093769d7de741fea059b0be042752c45f52ac757d` |

The lab builds use the V1 probe at base 7116317534 (V2 adds a compile-time guard), OMEGA_NIC_DIAG=1, TX set to 0 then 1, all other changes off. Take snapshots outside DPC context at approximately two-second intervals. Retain the last complete snapshot after each pass. Totals are sampled, not necessarily final. The Release path uses only the three-operation critical section in the local `xbox/port/cmake/XodkTransmit.cmake`. For a stock control configure with `-DKODI_XODK_TX_HANDOFF=OFF`. Never distribute the instrumentation, private configuration or captures.

The first clean control had an 18.108 s data gap. A later FTP control response still arrived and a new TCP connection reached the banner wait. Four echo misses do not prove continuous link loss. Distinguish handshake, banner and service latency on repeat tests.

## Eliminate Omega and file I/O

The local recipe is `xbox/xodk/tests/network/bulk/standalone/README.md` at `1eaa1da43f`. The XODK program sends deterministic RAM data over a single outbound socket, samples counters separately and returns to the dashboard. Run the same 607,868,280 bytes in each direction. Verify the payload and eight post-transfer exchanges on both endpoints. Two independent receipts matched per run, including normal shutdown and the original dashboard executable. The host also rejected corrupt and short payloads offline.

| Standalone XBE | To Xbox | From Xbox | TX descriptors | Premature |
| --- | ---: | ---: | ---: | ---: |
| `01bd0ba76867fa1676185afc18935bfa8118fb87ebea922973f1ae64da69b263` observer | 93.657 s | 56.781 s | 642,074 | 2 |
| `cbede856cf64a5c3f20040e40f5ddccb5c7384c128b22b9b6a40e6e18d90f882` TX only | 109.859 s | 56.562 s | 642,184 | 0 |

Both events first appeared during receipt (samples at 36.387 s and 48.429 s). A receiving TCP endpoint still transmits ACKs. A multidescriptor packet may have its callback on a later descriptor, so early retirement does not imply loss of every affected packet. The guarded receive leg still had multi-second slowdowns. A separate echo control began late in that leg and covered most of the return leg, with 72/72 replies each from gateway and Xbox. It cannot characterize the earlier gaps. No link change, bad receive, pool exhaustion, reservation retry or TX error counted. There was no FTP server or Omega checksum override here.

## Uninstrumented driver-only gate

After 1c988949e3 the protected image (built with the same source edits over 7116317534, XBE `21bca8806b933ba43c915a0556973394f8e8dce159ad663cdaafde0f0083e260`) uploaded in 100.043 s and read back in 57.833 s. Longest host callback gaps 0.175 s and 0.058 s. Both hashes matched. In chronological order the first control above needed 108.324 and 82.037 s with the 18.108 s gap. Different Wi-Fi conditions and one failure make these timing observations unsuitable for a throughput or failure-rate claim.

Open a fresh control connection after the readback. Time socket connect and FTP 220 banner separately. Close normally. Reopen authenticated FTP, check available space, then query HTTP status. Results were 4.03 ms, 5.14 ms, 64 ms and 18 ms respectively. A separate one-second echo test spanning the transfer and recovery got 205/205 replies from each endpoint. The gateway and Xbox peaks were 156 and 152 ms. Neither endpoint missed a reply. This was a stress run with no player or NIC observer. Do not ping continuously in movie acceptance runs.
