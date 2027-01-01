# XODK receive pressure under CPU load

This standalone XBE requests bounded ranges from the YouTube client used by Omega. It does not start Kodi or decode the media. It uses the real hardware clock and the SDK certificate bundle. It keeps only byte counts and timings. Use the regular Xbox kernel. A debugger that owns the network card can bypass the interrupt handler under test.

## Build and run

Use the same XODK 0.1.16-BETA SDK, source checkout and LLVM tools as the [Xbox application](../../../README.md#xodk-application). Supply the include directory of the application's nlohmann_json 3.12 checkout. From the repository root in PowerShell, with the SDK environment variables set, run

```powershell
$json = "C:/path/to/json/include"
foreach ($mode in "idle","loaded","serial") {
  $out = "xbox/build/nettest-$mode"
  $cpu = if ($mode -eq "idle") { "OFF" } else { "ON" }
  $serial = if ($mode -eq "serial") { "ON" } else { "OFF" }
  cmake -S xbox/xodk/tests/network -B $out -G Ninja `
    "-DCMAKE_TOOLCHAIN_FILE=$PWD/xbox/xodk/application/toolchain.cmake" `
    -DCMAKE_BUILD_TYPE=Release "-DJSON_INCLUDE_DIR=$json" `
    "-DLOAD_CPU=$cpu" "-DSERIAL_RANGES=$serial"
  cmake --build $out
}
```

Run each `xiso/default.xbe` with its adjacent `ca_bundle.pem` from an isolated, writable E drive folder. Results appear on screen and append to `D:\ranges.log`. Save each result before the next launch. The XBE stays on the final screen until a dashboard reset or reboot. Do not replace the installed dashboard.

* **idle** requests a 192 KiB video range and a 48 KiB audio range concurrently.
* **loaded** repeats that operation with two normal-priority threads continuously runnable.
* **serial** keeps that load, allows only one range at a time and raises the two readers to above normal. Omega only gives its temporary prefetch workers this priority.

The target is 48 pairs (11.25 MiB), with 100 ms between pairs. The test stops starting new pairs at 70 seconds. A request already in progress can extend the elapsed time. The first line reports whether CPU load is enabled. A failure to select either itag or establish HTTPS is separate from resource exhaustion.

## Interpreting the results

The build hashes a newline-normalized copy of the pinned driver and adds one atomic counter to the receive-no-buffer interrupt path in the build directory. The SDK installation is untouched. Each count is a reported interrupt status, not a count of lost packets or disconnects. Test under the same kernel and connection and compare the count, completed bytes and elapsed time. Watch for continued Ethernet responsiveness after the load stops.

On December 31, 2026 the initial standalone diagnostic on a 128 MiB console transferred 48 pairs in 13.226 seconds with no receive exhaustion. Under load it transferred 16 pairs in 72.507 seconds with 364 no-buffer events. Locally sampled descriptor ownership reached 64 of 64 in use. No link-change interrupts were observed. All 64 buffers were available again after the test.

Those measurements used a temporary driver copy that also wrote half-second snapshots to disk and a test harness with automatic return. The three reproducible targets above were build-tested. They omit the periodic sampling and automatic reboot. See the [hardware playback comparison](../../../YOUTUBE-RESOLUTION-TRIALS.md#network-retest-on-hardware) for the application fix and its limits.
