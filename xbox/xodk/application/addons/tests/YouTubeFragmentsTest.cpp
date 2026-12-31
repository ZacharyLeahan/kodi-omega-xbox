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
  auto media = Box("mdhd", zero + zero + zero + scale + scale);
  media += Box("hdlr", zero + zero + (video ? "vide" : "soun"));
  auto info = Box(video ? "vmhd" : "smhd", "") + Box("dinf", "");
  info += Box("stbl", Box("stsd", zero + one + Box(video ? "avc1" : "mp4a", "")));
  std::string track = Box("tkhd", std::string(24, '\0'));
  if (video)
    track += Box("edts", "");
  movie += Box("trak", track + Box("mdia", media + Box("minf", info)));
  auto tfhd = Box("tfhd", U32(video ? 0x2000a : 0x2002a) + one + one + one +
                  (video ? "" : zero));
  auto samples = video ? one + zero + zero + one + U32(0x10000) + zero : one + one + one + one;
  auto run = Box("trun", U32(video ? 0xe01 : 0x201) + scale + zero + samples);
  auto fragment = Box("moof", Box("traf", tfhd + Box("tfdt", zero + zero) + run));
  Write(fragment, fragment.size() - run.size() + 16, fragment.size() + 8);
  return Box("ftyp", "") + Box("moov", movie) + fragment + Box("mdat", video ? "AB" : "1234");
}

int main()
{
  auto v = Fixture(true), a = Fixture(false);
  auto result = Join(v, a);
  auto boxes = Children(result);
  assert(boxes.size() == 3 && boxes[1].substr(8) == "A12B34");
  auto tracks = Children(boxes[2].substr(8));
  auto table = Find(Find(Find(tracks[1], "mdia"), "minf"), "stbl");
  assert(Read(Find(table, "stco"), 16) == 16 && Read(Find(table, "stco"), 20) == 19);
  assert(Read(Find(table, "stss"), 12) == 1);
  assert(Read(Find(tracks[2], "tkhd"), 20) == 2);
  auto reject = [](View video, View audio) {
    try { Join(video, audio); }
    catch (const std::runtime_error&) { return; }
    assert(false);
  };
  reject(a, v);
  for (size_t len = 0; len < v.size(); ++len)
    reject(View(v).substr(0, len), a);
  Write(v, v.find("trun") + 8, UINT32_MAX);
  reject(v, a);
}
