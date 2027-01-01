# Private Beta 2 measurement index

[Candidate and decision](../../../../../BETA2-CANDIDATE.md) · [Public comparison](../results/README.md) · [Film sources and credit](../../../../../OPEN-MOVIES.md)

These are reviewed, derived measurements from local `release/beta2-candidate` at `99f6bcb777`. The archive, recordings, event logs and test harnesses remain local. To recheck a row with that checkout, find the label under `xbox/xodk/tests/playback/integration/beta2`. The first six seek variants live under `labels/beta2`. Digests below are SHA-256. Each movie row represents one run on the same 733 MHz, 128 MiB console and clean XBE `c535b0a32508f74685f6a3cb4fbfdee37e390055a9c97d29d62b01791f73b63a`. HTTP used Ethernet at the Xbox and Wi-Fi at the Windows server.

## Input and output identities

| Label | Test | Source | HDMI |
| --- | --- | --- | --- |
| rcB3 | Bunny disk Q3 | `50059822588ea4d44d867676d9e1d976f9471f76954a8c926a6d6f811dd11beb` | `e8522e8490e7c4daa991d149781cf989b59fd98f8a760a67fd7bbe03a66d329f` |
| rcB5 | Bunny HTTP Q5 | `c46b2964e4aa3bb5121ec1db4d41d71f69fff7c674be06077eae40afa52e9b09` | `c41015da4662aab1db87a13e30ac505666d70a1676a18fe106187befda1ce495` |
| rcS4 | Sintel HTTP Q4 | `8797e8f272fde517dcf1616d3a11c89cd01c27162c943ea12fcfb82c314ec3bc` | `21f91971f7b29c72953041688e119f4d91d4c0ceb6766f771d7386505cd6cd31` |
| diskS4 | Sintel local Q4 | `8797e8f272fde517dcf1616d3a11c89cd01c27162c943ea12fcfb82c314ec3bc` | `b597357034ca6181ca8fd219048b0faedefc639d691455ade29275b2311ce4f5` |
| peerS4 | Sintel HTTP Q4 repeat | `8797e8f272fde517dcf1616d3a11c89cd01c27162c943ea12fcfb82c314ec3bc` | `de48d368f74ca875d5aa7bf9d96a2e872077b200ddb8fd54f7cebab09987b7f8` |
| rcT3 | Tears HTTP Q3 | `144324f0a6995301fd810bcc8674b168870493d414807a3c60afc6966dbe9cd6` | `80fcc43bd593c75eacb3b65f43843c19b6fd90293ec53fb7b51e3770c8cf3796` |
| soak120 | Two-hour HTTP | `ccbd0d26073595e01494e1a63213c413303251dbfb5da7a2fe3b263d8665459c` | `3191e5eb6a7051b1660ba94452bc1a5287e8782444e4f2a3878a2e41975fc1a5` |
| rcClock | Flash and tone HTTP | `de30a7257c253d0210be04425adb4cca4479467d24c0b1b6d7da8aa9927a863b` | `de99562be3d55dcbc23ae6192f85aa2497689ed295403df3d6eff228a3308be8` |
| rcSD | SD local | `78dd4fbabe80ee9e41a545f092db6d2ed5ed29e6b470d2d966981bbfa6389985` | `bd5bf4464bdb72a43f1700788a5f8d516afb39b57cfcf2e695f82d8fb0b1eeba` |
| rcSub | SD with sidecar | `78dd4fbabe80ee9e41a545f092db6d2ed5ed29e6b470d2d966981bbfa6389985` | `1b1b03be52e33e38ff585972534d4dbb12fc261f96e0045c00987e825d39eaab` |

## Numbered film

Both Bunny captures measured 30.0001 visible fps, 1.000004×, zero missing IDs, 19,035 exact holds and 33.333 ms median, p95, p99 and worst complete hold. All 19,037 pictures appeared. No deep mute was detected in comparable windows. Both injected silence controls were detected. These are overlapping measurement windows. Silence, uncertain and out-of-range matches are excluded. The clock rows measure raw lead against the receiver.

| Label | Active / quiet / excluded | Clock matches | Progress change, ms | Lead p05 / median / p95, ms |
| --- | --- | --- | --- | --- |
| rcB3 | 113332 / 42288 / 8302 | 1246/1269 | 15.5 | 37.53 / 43.42 / 50.33 |
| rcB5 | 113021 / 42901 / 8002 | 1244/1269 | 16.88 | 65.72 / 71.79 / 77.98 |

## Film cadence

Only identifiable, clock-bracketed holds and pairs enter these counts. The two Sintel HTTP failures required a separate spatial check across sound discontinuities. For that reason a perfect fraction in this table is insufficient for a pass.

| Label | Normal holds | Alternating pairs | Waveform progress change, ms | Steps over 10 ms |
| --- | --- | --- | --- | --- |
| rcS4 | 15448/15448 | 15272/15272 | -703.0 | 1 |
| diskS4 | 15469/15469 | 15297/15297 | 22.5 | 0 |
| peerS4 | 15455/15462 | 15280/15289 | -276.125 | 1 |
| rcT3 | 12633/12633 | 12284/12284 | 18.25 | 0 |

## Interruptions

* At 793.208 s picture 19,037 held 74 ticks on the first Sintel HTTP run. The next 20 pictures took one tick each. This explains 700 ms net delay. Disk and the HTTP repeat held it for two ticks each.
* At 185.125 s picture 4,443 took 51 ticks on the HTTP repeat versus two on disk. Again 20 single-tick pictures followed. The waveform stepped −298.75 ms. Relative to camera arming, completed server writes stayed at 60,030,976 bytes from 187.923 to 190.684 s with a 64,440-byte open window. The first timeout episode appeared at 190.794 s. This sample clock precedes receiver time zero. See [journal 102](../../../../../PLAYBACK-JOURNAL.md#102--trace-the-second-sintel-hitch-from-the-other-end-of-the-wire).
* The HTTP endurance file reached 216,000 pictures with 11 wraps. Of 215,998 complete holds, 215,991 were exact, five were uncertain at capture timestamp anomalies and two were long. Both 900-picture boundary windows passed. Picture 203,252 held 250 ms before a 66.7 ms hold. The waveform changed by −256 ms. A direct PCM check found 250 ms of near-silence. The ordinary screen had excluded this region. See [the endurance decision](../../../../../BETA2-CANDIDATE.md#two-hours-over-http).

## Controls

Measured command to first correct visible picture in ms. All four positions are in request order, with cadence checked through the complete recovery window. LB3 means local Q3 and NB5 means HTTP Q5. Link the corresponding source digest above. The first six images are controls or trials. Only the last two use the frozen candidate.

| Trial | 68 / 13 / 88 / 28 percent | Ideal holds | XBE | HDMI |
| --- | --- | --- | --- | --- |
| ctlBaseA LB3 | 1270.6 / 1049.4 / 1092.9 / 812.3 | 589/589 | `23776ce108e29922d4468afafcc2cbb2c2dbbd18c59cfac40b2a25f971287948` | `c61d746f0a0bca0426b712877231dd7d455cc1105e18bf37bab712793f4b148e` |
| ctlIdle LB3 | 1262.6 / 1067.0 / 1089.3 / 774.5 | 586/586 | `0d9bff0d42e3cdbced8037ccc43fb48a29a28f0398b657fda2c745ebc626db0f` | `d846145817bd4e4b1606cf5332b5642af2ab035a80323cf29baba3399e6ed327` |
| ctlIndex LB3 | 1010.0 / 859.1 / 978.2 / 633.0 | 600/607 | `98e44ca54e443ee9d9a8db7aadec276781d77c5470c1b855e711e35d0ffaf81f` | `3b82b65a66cf7de026f026afd29a04bd7fb20c2d31c7d66a4923ef043944b63d` |
| ctlIndexB LB3 | 957.1 / 813.7 / 1030.6 / 581.3 | 614/622 | `5dbb13d6ffcaf3a4ee105bd551cb311f724846da1cf183f104ef177d4956f0a2` | `6cd61ea4c860ec0a0cde74305e8d19f7af84366ad267ea076aded45efef876e0` |
| ctlPrime LB3 | 934.9 / 815.1 / 1109.6 / 543.8 | 608/608 | `ba7959f8e07c2a813c26fab979b38e77866ebe8d6907cb00835b77b13e6d6b0d` | `7021ba54967fe333650d91c4c1e83297bb8cd0548e67a94d3a4e1f042631009a` |
| ctlReserve LB3 | 962.1 / 827.5 / 1119.1 / 598.7 | 606/606 | `9786ce8b81a34f07fb331082a06fcae93f142f89abab13502057e100589e3e67` | `49b33f99e1443237be330c5e31932b8aa4d535b0b32680f969e5592dcd44cc45` |
| ctlRCDisk LB3 | 977.4 / 832.5 / 1095.8 / 581.4 | 610/610 | `c535b0a32508f74685f6a3cb4fbfdee37e390055a9c97d29d62b01791f73b63a` | `ab1031ba659a3c2bc649b692c8a19b48681f272bc64ce0289cc2f543daab0c6e` |
| ctlRCNet NB5 | 1411.4 / 1133.4 / 1247.7 / 884.8 | 561/567 | `c535b0a32508f74685f6a3cb4fbfdee37e390055a9c97d29d62b01791f73b63a` | `61338f75e1852c4c5d820465c60d30c92eb9c795e6494c4400445c297694f910` |

Both control sessions on the candidate paused twice and resumed on the following numbered picture. Local opens took 795.8 and 776.6 ms, HTTP 1,001.7 and 951.0 ms. After the 88% HTTP seek, six holds were uneven. Four Stops removed the label and idle was checked separately.

## Reference and SD checks

Both references apply to the same 14-event HTTP capture. The 62.08 ms raw picture lead includes the common path. The relative result alone cannot establish absolute HDMI sync.

| Reference | Median path, ms | Relative median, ms | Reference capture |
| --- | ---: | ---: | --- |
| rcClockBias | 53.066 | 9.012 | `43c2c05dd4a64d6c28ec855a2acc07ccebba02c157dbd1e500f6ec3883079b8f` |
| repeatClock | 53.077 | 9.002 | `90848f45424d238703b4a9a86ab90bb28ce404db264a182ade8dfcb53e10b4f5` |

The SD film decoded 720×404 at 30 fps with stereo AAC. HDMI showed IDs 2,100 through 2,699 in sequence with 598 ideal holds on a 720p60 signal. A separate playback displayed two timed English sidecar cues.
