// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

// Narrow ISO BMFF adapter for two short, single-track, fragmented MP4s.
// Only relative media offsets are supported. Preserve sample timing and data.
namespace KODI::Xbox::YouTube::Fragments
{
using View = std::string_view;
inline void Require(bool ok)
{
  if (!ok)
    throw std::runtime_error("Unsupported fragmented MP4 layout.");
}

inline uint32_t Read(View s, size_t pos)
{
  Require(pos <= s.size() && s.size() - pos >= 4);
  auto p = reinterpret_cast<const unsigned char*>(s.data() + pos);
  return (uint32_t(p[0]) << 24) | (p[1] << 16) | (p[2] << 8) | p[3];
}

inline void Write(std::string& s, size_t pos, uint32_t value)
{
  Require(pos <= s.size() && s.size() - pos >= 4);
  for (unsigned i = 0; i < 4; ++i)
    s[pos + i] = static_cast<char>(value >> (24 - i * 8));
}

inline std::vector<View> Children(View s)
{
  std::vector<View> boxes;
  while (!s.empty())
  {
    auto size = Read(s, 0);
    Require(size >= 8 && size <= s.size() && boxes.size() < 128);
    boxes.push_back(s.substr(0, size));
    s.remove_prefix(size);
  }
  return boxes;
}

inline View Find(View parent, View type)
{
  Require(parent.size() >= 8);
  View match;
  for (auto box : Children(parent.substr(8)))
    if (box.substr(4, 4) == type)
    {
      Require(match.empty());
      match = box;
    }
  Require(!match.empty());
  return match;
}

inline std::string Box(View name, const std::string& data)
{
  std::string out(4, '\0');
  out.append(name).append(data);
  Write(out, 0, static_cast<uint32_t>(out.size()));
  return out;
}

inline std::string U32(uint32_t value)
{
  std::string out(4, '\0');
  Write(out, 0, value);
  return out;
}

struct Segment
{
  uint32_t offset, size, start, duration;
};

struct Index
{
  uint32_t scale{}, duration{}, delay{};
  std::vector<Segment> segments;
  std::string fileType, movie, track, defaults;

  // The initial range contains the file type, initialization metadata and
  // a version-zero, flat segment index. Reject nested and partial indexes.
  Index(View prefix, size_t total, bool video)
  {
    auto take = [&](View type) {
      auto size = Read(prefix, 0);
      Require(size >= 8 && size <= prefix.size() && prefix.substr(4, 4) == type);
      auto box = prefix.substr(0, size);
      prefix.remove_prefix(size);
      return box;
    };
    fileType = take("ftyp");
    auto moov = take("moov");
    auto index = take("sidx");
    auto mdia = Find(Find(moov, "trak"), "mdia");
    auto mdhd = Find(mdia, "mdhd");
    scale = Read(index, 16);
    Require(scale && scale <= 192000 && Read(index, 8) == 0 && Read(index, 12) == 1 &&
            Read(index, 20) == 0 && Read(index, 24) == 0 && Read(mdhd, 8) == 0 &&
            Read(mdhd, 20) == scale && Find(mdia, "hdlr").substr(16, 4) == (video ? "vide" : "soun"));
    movie = Find(moov, "mvhd");
    track = Find(moov, "trak");
    defaults = Find(Find(moov, "mvex"), "trex");
    auto tkhd = Find(track, "tkhd");
    Require(movie.size() == 108 && Read(movie, 8) == 0 && Read(movie, 20) == scale &&
            tkhd.size() == 92 && Read(tkhd, 8) < 0x1000000 && Read(tkhd, 20) == 1 &&
            defaults.size() == 32 && Read(defaults, 12) == 1);
    auto stsd = Find(Find(Find(mdia, "minf"), "stbl"), "stsd");
    Require(stsd.size() >= 24 && stsd.substr(20, 4) == (video ? "avc1" : "mp4a"));
    if (video)
    {
      for (auto child : Children(View(track).substr(8)))
        if (child.substr(4, 4) == "edts")
        {
          auto edit = Find(child, "elst");
          Require(Read(edit, 8) == 0 && Read(edit, 12) == 1);
          delay = Read(edit, 20);
          Require(delay <= scale);
        }
    }
    uint32_t count = Read(index, 28) & 65535;
    Require(count && count <= 4096 && index.size() == 32 + 12 * count);
    uint32_t offset = fileType.size() + moov.size() + index.size();
    for (size_t pos = 32; pos < index.size(); pos += 12)
    {
      auto bytes = Read(index, pos), ticks = Read(index, pos + 4);
      Require(bytes && bytes <= 2 * 1024 * 1024 && ticks && ticks <= 30 * scale &&
              offset <= total && bytes <= total - offset && ticks <= UINT32_MAX - duration);
      segments.push_back({offset, bytes, duration, ticks});
      offset += bytes;
      duration += ticks;
    }
    Require(offset == total && duration == Read(mdhd, 24));
  }

  size_t Locate(int64_t milliseconds) const
  {
    auto tick = uint64_t(std::clamp<int64_t>(milliseconds, 0, UINT32_MAX)) * scale / 1000;
    auto it = std::upper_bound(segments.begin(), segments.end(), tick,
                               [](uint64_t t, const Segment& s) { return t < s.start; });
    return size_t(it - segments.begin()) - 1;
  }
};

// FFmpeg reads only the codec descriptions. Feed compressed packets directly
// in decode order so a long video fragment cannot starve the audio clock.
inline std::string Init(const Index& v, const Index& a)
{
  std::string movie = v.movie, track = a.track, defaults = a.defaults;
  Write(movie, 104, 3);
  auto tkhd = Find(track, "tkhd");
  Write(track, tkhd.data() - track.data() + 20, 2);
  Write(track, tkhd.data() - track.data() + 28, uint64_t(a.duration) * v.scale / a.scale);
  Write(defaults, 12, 2);
  return v.fileType + Box("moov", movie + v.track + track + Box("mvex", v.defaults + defaults));
}

struct Sample
{
  uint32_t offset, size, composition;
  bool sync;
};

struct Run
{
  uint32_t step{};
  std::vector<Sample> samples;

  Run(View input, const Segment& seg, bool video)
  {
    auto parts = Children(input);
    Require(input.size() == seg.size && parts.size() == 2 &&
            parts[0].substr(4, 4) == "moof" && parts[1].substr(4, 4) == "mdat");
    auto fragment = parts[0];
    auto traf = Find(fragment, "traf");
    auto tfhd = Find(traf, "tfhd");
    auto tfdt = Find(traf, "tfdt");
    auto run = Find(traf, "trun");
    Require(Read(tfhd, 8) == (video ? 0x2000au : 0x2002au) && Read(tfhd, 12) == 1 &&
            Read(tfhd, 16) == 1 && Read(run, 8) == (video ? 0xe01u : 0x201u) &&
            Read(run, 16) == fragment.size() + 8);
    step = Read(tfhd, 20);
    Require(step && step <= 65536 && Read(tfdt, 8) == 0 && Read(tfdt, 12) == seg.start);
    uint32_t count = Read(run, 12);
    size_t stride = video ? 12 : 4;
    Require(count && count <= 4096 && count * step == seg.duration && run.size() == 20 + count * stride);
    uint32_t offset = fragment.size() + 8;
    for (size_t i = 20; i < run.size(); i += stride)
    {
      auto bytes = Read(run, i);
      Require(bytes && bytes <= input.size() - offset);
      samples.push_back({offset, bytes, video ? Read(run, i + 8) : 0,
                         !video || !(Read(run, i + 4) & 0x10000)});
      offset += bytes;
    }
    Require(offset == input.size() && samples.front().sync);
  }
};
} // namespace KODI::Xbox::YouTube::Fragments
