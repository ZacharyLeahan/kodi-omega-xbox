# Standalone candidate for the uSmooth scratch tree

This is the copy-renderer experiment without the lifecycle markers, picture checksum or queue statistics in the MP4 translation unit. The measured diagnostic patches and their [results](../README.md) are separate. These files do not modify the SDK.

Start with an isolated prepared XODK uSmooth stage, after the queue, pace, reserve and coverage patches. Skip the lifecycle marker generator. Keep the existing limited-memory SD graphics and video Stop experiments for a comparable 64 MiB test. Preserve the same header and object layout across all linked consumers. The input SHA-256 for LF-normalized `xbmc/cores/XboxMP4.cpp` is `0c3c5b276591997a30e1193d40fa8cbd4664a77aa967f1553f4dc19b6fd721cc`.

Set KIT to this directory. In the scratch stage run the following commands.

```sh
git apply --check --whitespace=error "$KIT/uSmooth.patch"
cp "$KIT"/XboxPageFrames.inc "$KIT"/XboxPacketLead.inc xbmc/cores/
git apply --whitespace=error "$KIT/uSmooth.patch"
```

The resulting source SHA-256 is `8cdc726ab7c760ca1f5834ba00a81e3ba0b7cdfe00d3c2f5be153bd7bafbdf55`. The XODK translation unit compiled without OMEGA_YOUTUBE_TRACE or VERIFY_64_PIXELS. Its compact queue is conditional on the 64 MiB page callback. This narrows the earlier control's non-YouTube file guard, and a disabled packet queue avoids 16 empty packet frees on close. Release failure logs an error. The candidate retains normal decoder filtering, its reference picture requirements and GL uploads.

For a [four-open smoke check](../quiet.csv), that uninstrumented MP4 object was linked into the existing lifecycle application around it. The outer player still logged worker and audio teardown and used a GPU fence. Three pause, resume, seek and Stop controls and one Part 2 natural completion returned to idle Home. These checks used application status and lifecycle events. The optional hidden-window image probe did not yield a usable image. This build has no MP4 handoff or audio-empty counters. It cannot serve as a clean release performance benchmark.

Before enabling this path, verify release startup memory, sustained cadence, HDMI audio continuity, paused and reverse seeks, EOF and navigation in more than one launch window on a real 64 MiB console. Keep the original path for expanded systems. This experiment does not establish stock-console support.
