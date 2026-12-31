# HTTPS initialization in xemu

This test isolates XODK TLS startup from Omega, FFmpeg and Invidious. It disables the saved seed, requests random bytes twice, loads the CA bundle, enforces certificate dates and fetches https://www.youtube.com/robots.txt. PASS requires both calls to succeed, no saved seed read, and a verified HTTP 200 with a nonempty body.

## Running the test

Use XODK v0.1.16-BETA (95f3df3f), matching XODK_SDK and XODK_SOURCE, LLVM, CMake and Ninja. Initialize third_party/lwip and third_party/mbedtls in the SDK source checkout. From the Omega root in PowerShell with these tools on PATH, run

```powershell
$out = "xbox/build/https-xemu"
cmake -S xbox/xodk/tests/https -B $out -G Ninja `
  "-DCMAKE_TOOLCHAIN_FILE=$PWD/xbox/xodk/application/toolchain.cmake" `
  -DCMAKE_BUILD_TYPE=Release -DKODI_XEMU_RDRAND=ON
cmake --build $out
& "$env:XODK_SDK/bin/extract-xiso.exe" -c (Resolve-Path "$out/xiso").Path (Join-Path $PWD "xbox/build/https-xemu.iso")
```

Boot the ISO in a fresh networked 128 MiB xemu session with a correct clock and `-cpu pentium3,+rdrand` (quote the CPU argument in PowerShell). For the stock control set the option OFF, use a different build and ISO name and omit the CPU argument. Repeat cold boots because stock results vary. For the full application use the regular XODK build environment and `bash xbox/xodk/application/build.sh --xemu-rdrand`. Output goes to `xbox/build/omega-xodk-xemu`. Ordinary builds keep the SDK default.

**For isolated emulator tests only.** Never ship this build or install it on a physical Xbox. Use fresh boots without deterministic seeds (`-seed`), record/replay, or restored or cloned VM state. The guest cannot check those conditions. In the tested xemu revision the [RDRAND helper](https://github.com/xemu-project/xemu/blob/04ff7fb4a750496e311498550bfb8ce5f54b7534/target/i386/tcg/int_helper.c) uses [guest randomness](https://github.com/xemu-project/xemu/blob/04ff7fb4a750496e311498550bfb8ce5f54b7534/util/guest-random.c) backed by the host in normal operation.

## Diagnosis

On failing boots the [SDK timing source](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/network/tls/random.cpp) observed fewer than 32 distinct low bytes of 4096 timing gaps. An instrumented probe recorded the health check failure and CTR_DRBG seed result -52. Reading a previous seed did not repair it. The SDK records the initial failure through std::call_once. Even an experimental eight fresh attempts with a delay failed on one boot.

The opt-in build checks the SDK source digest, generates a copy in the build tree and changes only the registered strong source. It checks CPUID and requires eight successful 32-bit RDRAND reads per request. Missing support or a failed read returns an entropy error. Mbed TLS still seeds CTR_DRBG and verifies certificates. The SDK checkout stays untouched. Retire this adapter once the SDK provides a supported emulator source that passes the same cold-boot checks.

## Local evidence

Windows xemu 0.8.140, 128 MiB, XODK v0.1.16-BETA. No physical console results.

| Build | Result |
| --- | --- |
| Stock standalone, default CPU | One pass and one seed failure on consecutive boots |
| Emulator standalone, default CPU | Failed closed on both RNG calls |
| Emulator standalone, +rdrand | Two cold boots seeded in 3 and 4 ms without a saved seed. Both verified HTTP 200, 792 bytes |
| Omega with +rdrand | Two boots reached Insignia and YouTube. Three active test titles each time. The media host returned HTTP 403 on both attempts. |

The response size and Insignia counts can change. HTTP 403 is a separate playback blocker. Local XBE SHA-256 values follow.

```text
c9d3b9d4d5316ab64905b0b4eaf41011685a8076cd235ad4804f129b2b40cd25  stock probe
bddd62da119debe7827f0f8e0ec415bb9092beaacd4214122a35e19f4b45b1e3  emulator probe
f9244f17ec66c3e0dcbf9a6f8cb901c943a70b3850218a8c9892779400b3f474  Omega direct YouTube diagnostic with emulator entropy
```
