// SPDX-License-Identifier: GPL-2.0-or-later
#include "../YouTubeFragments.h"
#include <cassert>

using namespace KODI::Xbox::YouTube::Fragments;

// Tiny synthetic tracks with two video samples and four audio samples.
std::string Fixture(bool video)
{
  const auto scale = U32(video ? 2 : 4);
  const auto zero = U32(0), one = U32(1);
  auto movie = Box("mvhd", zero + zero + zero + scale + std::string(84, '\0'));
  auto media = Box("mdhd", zero + zero + zero + scale + U32(video ? 4 : 8));
  media += Box("hdlr", zero + zero + (video ? "vide" : "soun"));
  auto info = Box(video ? "vmhd" : "smhd", "") + Box("dinf", "");
  info += Box("stbl", Box("stsd", zero + one + Box(video ? "avc1" : "mp4a", "")));
  std::string track = Box("tkhd", zero + zero + zero + one + std::string(68, '\0'));
  movie += Box("mvex", Box("trex", zero + one + std::string(16, '\0')));
  movie += Box("trak", track + Box("mdia", media + Box("minf", info)));
  auto tfhd = Box("tfhd", U32(video ? 0x2000a : 0x2002a) + one + one + one +
                  (video ? "" : zero));
  auto samples = video ? one + zero + zero + one + U32(0x10000) + zero : one + one + one + one;
  auto run = Box("trun", U32(video ? 0xe01 : 0x201) + scale + zero + samples);
  auto fragment = Box("moof", Box("traf", tfhd + Box("tfdt", zero + zero) + run));
  Write(fragment, fragment.size() - run.size() + 16, fragment.size() + 8);
  fragment += Box("mdat", video ? "AB" : "1234");
  auto entry = U32(fragment.size()) + scale + U32(0x90000000);
  auto index = Box("sidx", zero + one + scale + zero + zero + U32(2) + entry + entry);
  auto first = fragment;
  Write(fragment, fragment.find("tfdt") + 8, video ? 2 : 4);
  return Box("ftyp", "") + Box("moov", movie) + index + first + fragment;
}

int main()
{
  auto v = Fixture(true), a = Fixture(false);
  Index video(v, v.size(), true), audio(a, a.size(), false);
  assert(video.Locate(0) == 0 && video.Locate(999) == 0);
  assert(video.Locate(1000) == 1 && video.Locate(2000) == 1);
  auto result = Init(video, audio);
  auto boxes = Children(result);
  auto tracks = Children(boxes[1].substr(8));
  assert(Read(Find(tracks[2], "tkhd"), 20) == 2);
  auto seg = video.segments[1];
  Run run(View(v).substr(seg.offset), seg, true);
  assert(run.samples.size() == 2 && run.samples[0].sync && !run.samples[1].sync);
  assert(v[seg.offset + run.samples[1].offset] == 'B');
  auto reject = [](auto work) {
    try { work(); }
    catch (const std::runtime_error&) { return; }
    assert(false);
  };
  reject([&] { Index wrong(a, a.size(), true); });
  reject([&] { Index wrong(v, v.size() + 1, true); });
  for (size_t len = 0; len < video.segments[0].offset; ++len)
    reject([&] { Index truncated(View(v).substr(0, len), v.size(), true); });
  Write(v, v.find("trun", seg.offset) + 8, UINT32_MAX);
  reject([&] { Run invalid(View(v).substr(seg.offset), seg, true); });
}
