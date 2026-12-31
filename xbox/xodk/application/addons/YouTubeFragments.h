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

// A regular MP4 sample table avoids feeding seconds of video to Omega before
// the audio clock can start. Each chunk carries one compressed sample.
struct Track
{
  bool video;
  uint32_t scale;
  uint32_t step{};
  View description;
  std::vector<View> samples;
  std::string sync, offsets, composition, sizes;

  Track(View input, bool isVideo) : video(isVideo)
  {
    const auto parts = Children(input);
    Require(parts.size() >= 4 && parts[0].substr(4, 4) == "ftyp" && parts[1].substr(4, 4) == "moov");
    description = Find(parts[1], "trak");
    auto media = Find(description, "mdia");
    auto mdhd = Find(media, "mdhd");
    Require(Read(mdhd, 8) == 0 && Read(Find(description, "tkhd"), 8) < 0x1000000);
    Require(Find(media, "hdlr").substr(16, 4) == (video ? "vide" : "soun"));
    scale = Read(mdhd, 20);
    Require(scale && scale <= 192000 && Read(Find(parts[1], "mvhd"), 20) == scale);
    for (size_t i = 2; i < parts.size(); ++i)
    {
      if (parts[i].substr(4, 4) == "sidx")
        continue;
      Require(parts[i].substr(4, 4) == "moof" && i + 1 < parts.size() &&
              parts[i + 1].substr(4, 4) == "mdat");
      AddRun(parts[i], parts[i + 1].substr(8));
      ++i;
    }
    Require(!samples.empty() && samples.size() * step == Read(mdhd, 24) &&
            samples.size() * step <= 30 * scale && (!video || !sync.empty()));
  }

  void AddRun(View fragment, View data)
  {
    auto traf = Find(fragment, "traf");
    auto tfhd = Find(traf, "tfhd");
    auto tfdt = Find(traf, "tfdt");
    auto run = Find(traf, "trun");
    // Only the tested single-track layouts with explicit sizes, constant
    // duration and a data offset relative to the start of the fragment.
    Require(Read(tfhd, 8) == (video ? 0x2000au : 0x2002au) && Read(tfhd, 12) == 1 &&
            Read(tfhd, 16) == 1 && Read(run, 8) == (video ? 0xe01u : 0x201u) &&
            Read(run, 16) == fragment.size() + 8);
    if (!step)
      step = Read(tfhd, 20);
    Require(step && step <= 65536 && step == Read(tfhd, 20) &&
            Read(tfdt, 8) == 0 && Read(tfdt, 12) == samples.size() * step);
    uint32_t count = Read(run, 12);
    size_t stride = video ? 12 : 4;
    Require(count && count <= 4096 - samples.size() && run.size() == 20 + count * stride);
    for (size_t i = 20; i < run.size(); i += stride)
    {
      auto bytes = Read(run, i);
      Require(bytes && bytes <= data.size());
      samples.push_back(data.substr(0, bytes));
      sizes += U32(bytes);
      data.remove_prefix(bytes);
      if (video)
      {
        if (!(Read(run, i + 4) & 0x10000))
          sync += U32(samples.size());
        composition += U32(1) + U32(Read(run, i + 8));
      }
    }
    Require(data.empty());
  }

  uint32_t Duration(uint32_t movieScale) const
  {
    return uint64_t(samples.size()) * step * movieScale / scale;
  }

  std::string Build(uint32_t movieScale) const
  {
    auto count = U32(samples.size());
    auto media = Find(description, "mdia");
    auto info = Find(media, "minf");
    auto stsd = Find(Find(info, "stbl"), "stsd");
    Require(stsd.substr(20, 4) == (video ? "avc1" : "mp4a"));
    std::string table(stsd);
    table += Box("stts", U32(0) + U32(1) + count + U32(step));
    if (video)
    {
      table += Box("ctts", U32(0) + count + composition);
      table += Box("stss", U32(0) + U32(sync.size() / 4) + sync);
    }
    table += Box("stsc", U32(0) + U32(1) + U32(1) + U32(1) + U32(1));
    table += Box("stsz", U32(0) + U32(0) + count + sizes);
    table += Box("stco", U32(0) + count + offsets);
    std::string minf(Find(info, video ? "vmhd" : "smhd"));
    minf.append(Find(info, "dinf"));
    std::string mdia(Find(media, "mdhd"));
    mdia.append(Find(media, "hdlr"));
    std::string track(Find(description, "tkhd"));
    Write(track, 20, video ? 1 : 2);
    Write(track, 28, Duration(movieScale));
    if (video)
      track.append(Find(description, "edts"));
    return Box("trak", track + Box("mdia", mdia + Box("minf", minf + Box("stbl", table))));
  }
};

inline std::string Join(View video, View audio)
{
  Require(video.size() <= 3 * 1024 * 1024 && audio.size() <= 1024 * 1024);
  Track v(video, true), a(audio, false);
  const auto parts = Children(video);
  std::string header(Find(parts[1], "mvhd"));
  Require(header.size() == 108 && Read(header, 8) == 0);
  Write(header, 104, 3);
  Write(header, 24, std::max(v.Duration(v.scale), a.Duration(v.scale)));
  std::string out(parts[0]);
  out.reserve(video.size() + audio.size() + 65536);
  auto begin = out.size();
  out += Box("mdat", "");
  size_t vi = 0, ai = 0;
  while (vi < v.samples.size() || ai < a.samples.size())
  {
    // Compare decode timestamps in their original time bases without rounding.
    if (ai == a.samples.size() || (vi < v.samples.size() &&
        uint64_t(vi) * v.step * a.scale <= uint64_t(ai) * a.step * v.scale))
    {
      v.offsets += U32(out.size());
      out.append(v.samples[vi++]);
    }
    else
    {
      a.offsets += U32(out.size());
      out.append(a.samples[ai++]);
    }
  }
  Write(out, begin, out.size() - begin);
  out += Box("moov", header + v.Build(v.scale) + a.Build(v.scale));
  return out;
}
} // namespace KODI::Xbox::YouTube::Fragments
