// SPDX-License-Identifier: GPL-2.0-or-later
// Run through test_seek_reserve.py. These are logical field shims, not an FFmpeg ABI.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>

enum
{
  AV_CODEC_ID_MPEG4 = 1,
  AV_CODEC_ID_AAC,
  AV_PROFILE_MPEG4_SIMPLE,
  AV_PROFILE_AAC_LOW,
  AVINDEX_DISCARD_FRAME = 2
};
struct AVCodecContext
{
  int codec_id{}, profile{}, width{}, height{}, has_b_frames{}, sample_rate{};
  struct
  {
    int nb_channels{};
  } ch_layout;
};
struct AVIndexEntry
{
  int64_t pos{}, timestamp{};
  int flags{}, size{1200};
};
struct AVStream
{
  int64_t nb_frames{180}, start_time{}, duration{180 * 512};
  struct
  {
    int num{1}, den{15360};
  } time_base;
  int count{180}, missing{-1};
  AVIndexEntry entries[180];
};
struct AVFormatContext
{
  int nb_streams{2}, iformat{1};
  AVStream* streams[2];
};
static int av_find_input_format(const char* name)
{
  return std::strcmp(name, "mov") == 0;
}
static int avformat_index_get_entries_count(AVStream* stream)
{
  return stream->count;
}
static int accesses;
static const AVIndexEntry* avformat_index_get_entry(AVStream* stream, int i)
{
  ++accesses;
  assert(i >= 0 && i < stream->count && accesses <= 61);
  return i == stream->missing ? nullptr : &stream->entries[i];
}

// Inject the production reserve helper here.

static constexpr unsigned normal = 38880;

int main()
{
  constexpr int64_t MiB = 1024 * 1024;
  constexpr unsigned moderate = 135 * 48;
  AVStream v, a;
  AVFormatContext format{2, 1, {&v, &a}};
  AVCodecContext video{AV_CODEC_ID_MPEG4, AV_PROFILE_MPEG4_SIMPLE, 1280, 720};
  AVCodecContext audio{AV_CODEC_ID_AAC, AV_PROFILE_AAC_LOW, 0, 0, 0, 48000, {2}};
  const int64_t start = int64_t{1} << 31;
  int64_t bytes = start + 16 * MiB;
  int64_t ms = 1234;
  auto reserve = [&](unsigned initial = normal) {
    accesses = 0;
    return DiskSeekReserve(&format, &video, &audio, bytes, ms, initial);
  };
  // 1,234 ms first admits picture 38, including exactly 60 sample intervals
  // up to picture 98. Keep byte positions above the signed 32-bit boundary.
  for (int i = 0; i < 180; ++i)
  {
    v.entries[i].timestamp = i * 512;
    v.entries[i].pos = start + i * 32000;
  }
  auto setSpan = [&](int64_t span) {
    for (int i = 1; i < 180 - 38; ++i)
      v.entries[38 + i].pos = v.entries[38].pos + span * i / 60;
  };
  setSpan(3 * MiB - 1);
  assert(reserve() == moderate);
  setSpan(3 * MiB);
  assert(reserve() == moderate && accesses == 61);
  assert(reserve(4000) == 4000);
  setSpan(3 * MiB + 1);
  assert(reserve() == normal);
  setSpan(8 * MiB);
  assert(reserve() == normal);
  setSpan(2 * MiB);
  assert(reserve() == moderate);
  assert(DiskSeekReserve(&format, &video, nullptr, bytes, ms, normal) == normal);

  // Change a single condition at a time. Each must restore ordinary startup.
  auto reject = [&](auto& field, auto bad) {
    const auto saved = field;
    field = bad;
    assert(reserve() == normal);
    field = saved;
  };
  reject(format.nb_streams, 3);
  reject(format.iformat, 0);
  reject(video.codec_id, 0);
  reject(video.profile, -1);
  reject(video.width, 640);
  reject(video.height, 576);
  reject(video.has_b_frames, 1);
  reject(audio.codec_id, 0);
  reject(audio.profile, -1);
  reject(audio.sample_rate, 44100);
  reject(audio.ch_layout.nb_channels, 1);
  reject(a.nb_frames, 0);
  reject(a.count, 179);
  reject(v.nb_frames, INT64_MAX);
  reject(v.count, 179);
  reject(v.duration, v.duration - 1);
  reject(v.start_time, INT64_MIN);
  reject(v.time_base.num, 0);
  reject(v.time_base.num, INT32_MIN);
  reject(v.time_base.num, INT32_MAX);
  reject(v.time_base.den, 0);
  reject(v.time_base.den, -1);
  reject(v.time_base.den, 1001);
  reject(ms, INT64_MIN);
  reject(ms, INT64_MAX);
  reject(ms, 0);
  reject(ms, 4000);
  reject(bytes, INT64_MIN);
  reject(bytes, v.entries[98].pos + v.entries[98].size - 1);
  for (int i = 38; i <= 98; ++i)
  {
    auto& e = v.entries[i];
    reject(v.missing, i);
    reject(e.flags, AVINDEX_DISCARD_FRAME);
    reject(e.timestamp, e.timestamp - 1);
    reject(e.size, 0);
    reject(e.size, -1);
    reject(e.pos, -1);
    reject(e.pos, INT64_MAX);
    if (i > 38)
      reject(e.pos, v.entries[i - 1].pos + v.entries[i - 1].size - 1);
  }
  assert(reserve() == moderate);
  std::puts("PASS seek reserve boundaries, fallback and all 61 index positions");
}
