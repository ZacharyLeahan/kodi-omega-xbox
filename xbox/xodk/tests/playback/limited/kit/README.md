# Isolated Omega port trials

These are two independent patches for a disposable **prepared Xbox** source directory. Both were tested against the Omega tree based on de277279f3a18181ef19ba3a431e69c62258c3e6. The exact source IDs below are SHA-256 after LF normalization. The working copy can differ from its HEAD. No SDK or desktop source changes are required.

## SD graphics budget

[sd-memory.patch](sd-memory.patch) targets `xbmc/windowing/xbox/WinSystemXboxGL.cpp`, with source ID `b170c04704e295cbce898e12168b694eb0b29f5a29c7df14a9bb3f89a72040d6`. Its authoritative overlay is `xbox/port/xbmc/windowing/xbox/WinSystemXboxGL.cpp`. The existing 720p branch remains in place. At 480 or 576 output lines and a known title budget of at most 64 MiB, the patch requests double buffering, no depth or stencil and 512 KiB GL staging. The decision uses the budget, including any XBE title limit, independently of current free pages. It does not change mode selection, source resolution, decoder settings or the 128 MiB unrestricted SD path. Ensure SD is selectable for the test. The experiment omitted `KODI_XBOX_PREFER_720P` in the affected translation unit, equivalent to switching off `KODI_XBOX_HD_MENUS` for mode selection. PAL and depth-dependent visual effects still need separate testing.

## RPC video Stop

[video-stop.patch](video-stop.patch) targets `xbmc/PlayListPlayer.cpp`, with source ID `fff6a4309e131b780fb809d2835efb53bafa85eb6cb4df964dac5f249a40d2f6`. The authoritative input is the **shared** file `xbmc/PlayListPlayer.cpp`, listed in `xbox/shared-files.txt`. There is no existing port overlay for it. For a maintained Xbox-only change, add a count-checked transformation to `xbox/prepare.py` when staging this shared input. A full overlay would require taking the file out of the shared list and maintaining the entire copy. Rebuilding the generated tree otherwise overwrites local changes.

The change is guarded by both `XODK` and `KODI_XODK_APPLICATION`. In `PLAYLIST::CPlayListPlayer`'s TMSG_MEDIA_STOP branch it skips early PreviousWindow only for an active fullscreen video. The port's existing `CApplication::StopPlaying` in `xbox/port/xbmc/application/Application.cpp` closes the player, then restores the previous window. Other branches still apply to inactive players, audio, slideshows and games. Natural EOF and the controller path are separate. An EOF racing the two active-player checks, non-Home launch contexts, games, slideshows and physical console behavior need additional coverage. Idle and invalid player IDs are rejected earlier by RPC, so those checks exercise dispatch safety at the API boundary.

## Reproduction

Make an independent staging copy with ordinary files, outside any working tree. Confirm line endings and source IDs. In that copy run these commands with an absolute path to this kit as KIT. The patches apply independently in either order.

```sh
git apply --check --whitespace=error "$KIT/sd-memory.patch"
git apply --check --whitespace=error "$KIT/video-stop.patch"
git apply --whitespace=error "$KIT/sd-memory.patch"
git apply --whitespace=error "$KIT/video-stop.patch"
```

Both patches passed apply checks, exact post-image checks and reverse checks in a two-file sandbox. Recompile the affected objects with the XODK app definitions, relink and package normally. Keep the same test inputs and profile. On both RAM configurations verify Home, a pause/resume, a 45% seek, Stop during playback, Stop while paused, natural completion, replay, idle rejection and an audio-only control. Use application lifecycle markers to catch decoder errors that otherwise look like a successful Stop. [Results](../README.md) include the separate diagnostic A/B and the exact combined build without the reduced queue.

The separate [preload-size diagnostic](compare_image.py) accepts only pinned laboratory input pairs. It has no role in building either patch. The optional MM_STATISTICS snapshot and throw test are [separate diagnostics](../SDK.md).
