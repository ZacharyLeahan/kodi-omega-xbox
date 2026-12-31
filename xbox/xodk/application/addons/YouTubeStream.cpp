// SPDX-License-Identifier: GPL-2.0-or-later
#include "YouTubeStream.h"
#include "YouTubeProbe.h"
#include "InvidiousApi.h"
#include "AddonUI.h"
#include "FileItem.h"
#include "application/Application.h"
#include "guilib/GUIKeyboardFactory.h"
#include "utils/Variant.h"
#include <cstring>
#include <future>
#include <mutex>
#include <cstdio>
extern "C" {
#include <libavcodec/avcodec.h>
}

namespace KODI::Xbox::YouTube
{
namespace
{
using namespace Fragments;
namespace UI = AddonUI;
using Invidious::Video;

struct Lane
{
  const Session& session;
  Source source;
  bool video;
  std::atomic<size_t> received{};
  std::string prefix;
  Index index;
  std::string bytes;
  std::unique_ptr<Run> run;
  size_t current{}, sample{};
  std::future<std::string> next;

  Lane(const Session& s, Source src, bool picture)
    : session(s), source(std::move(src)), video(picture),
      prefix(Range(source, session.settings, 0, std::min<size_t>(65536, source.size))),
      index(prefix, source.size, video)
  {
    received = prefix.size();
  }

  ~Lane()
  {
    if (next.valid())
      next.wait();
  }

  std::string Download(size_t number)
  {
    const auto& seg = index.segments[number];
    std::string data;
    if (seg.offset < prefix.size())
      data = prefix.substr(seg.offset, seg.size);
    while (data.size() < seg.size)
    {
      const auto amount = std::min<size_t>(192 * 1024, seg.size - data.size());
      data += Range(source, session.settings, seg.offset + data.size(), amount);
      received += amount;
    }
    return data;
  }

  void Load(size_t number)
  {
    if (run && number == current)
    {
      sample = 0;
      return;
    }
    if (next.valid() && number == current + 1)
      bytes = next.get();
    else
    {
      if (next.valid())
      {
        next.wait();
        next = {};
      }
      bytes = Download(number);
    }
    current = number;
    sample = 0;
    run = std::make_unique<Run>(bytes, index.segments[number], video);
  }

  bool Ready()
  {
    if (sample == run->samples.size())
    {
      if (current + 1 == index.segments.size())
        return false;
      Load(current + 1);
    }
    if (!next.valid() && current + 1 < index.segments.size())
      next = std::async(std::launch::async, [this, n = current + 1] { return Download(n); });
    return true;
  }

  int64_t Dts() const
  {
    return int64_t(index.segments[current].start) + int64_t(sample) * run->step - index.delay;
  }

  int Packet(AVPacket* packet)
  {
    const auto& entry = run->samples[sample];
    if (av_new_packet(packet, entry.size) < 0)
      return AVERROR(ENOMEM);
    std::memcpy(packet->data, bytes.data() + entry.offset, entry.size);
    packet->stream_index = video ? 0 : 1;
    packet->dts = Dts();
    packet->pts = Dts() + entry.composition;
    packet->duration = run->step;
    if (entry.sync)
      packet->flags |= AV_PKT_FLAG_KEY;
    ++sample;
    return 0;
  }
};

class Playback final : public Stream
{
  std::shared_ptr<Session> session;
  Lane video, audio;
  std::string header;
  std::atomic<int64_t> drawn{-1};
  bool report{true};

  void Trace(const char* action, int64_t time)
  {
#ifdef OMEGA_YOUTUBE_TRACE
    // Emulator-only measurements. No search terms, IDs, URLs or headers.
    if (auto f = std::fopen("Q:\\yt-stream.log", "a"))
    {
      std::fprintf(f, "%s ms=%lld v=%u a=%u received=%u total=%u\n", action,
                   static_cast<long long>(time), video.index.segments[video.current].offset,
                   audio.index.segments[audio.current].offset,
                   unsigned(video.received + audio.received), unsigned(video.source.size + audio.source.size));
      std::fclose(f);
    }
#endif
  }

public:
  Playback(std::shared_ptr<Session> s, const nlohmann::json& formats)
    : session(std::move(s)),
      video(*session, Select(formats, 133, "video/mp4; codecs=\"avc1.", 512 * 1024 * 1024), true),
      audio(*session, Select(formats, 140, "audio/mp4; codecs=\"mp4a.", 256 * 1024 * 1024), false),
      header(Init(video.index, audio.index))
  {
    video.Load(0);
    audio.Load(0);
    Trace("open", 0);
  }

  const std::string& Header() const override { return header; }
  double Duration() const override { return double(video.index.duration) / video.index.scale; }
  double Fps() const override { return double(video.index.scale) / video.run->step; }

  void Presented(int64_t ms) override
  {
    int64_t previous = -1;
    drawn.compare_exchange_strong(previous, ms);
  }

  int Read(AVPacket* packet) override
  {
    try
    {
      if (report && drawn >= 0)
      {
        Trace("draw", drawn);
        report = false;
      }
      bool v = video.Ready(), a = audio.Ready();
      if (!v && !a)
        return AVERROR_EOF;
      if (v && (!a || video.Dts() * audio.index.scale <= audio.Dts() * video.index.scale))
        return video.Packet(packet);
      return audio.Packet(packet);
    }
    catch (const std::exception&)
    {
      Trace("range-read-failed", -1);
      return AVERROR(EIO);
    }
  }

  bool Seek(int64_t ms) override
  {
    try
    {
      video.Load(video.index.Locate(ms));
      audio.Load(audio.index.Locate(ms));
      Trace("seek", ms);
      drawn = -1;
      report = true;
      return true;
    }
    catch (const std::exception&)
    {
      Trace("seek-failed", -1);
      return false;
    }
  }
};

std::mutex lock;
std::string pendingPath;
std::shared_ptr<Stream> pending;

std::string Text(const nlohmann::json& field)
{
  auto result = field.value("simpleText", std::string{});
  if (field.contains("runs"))
    for (const auto& item : field["runs"])
      result += item.value("text", std::string{});
  return result;
}

} // namespace

std::vector<SearchResult> FindVideos(const std::string& query)
{
  Session session;
  nlohmann::json request;
  request["query"] = query;
  request["context"]["client"] = {{"clientName", "MWEB"}, {"clientVersion", "2.20241202.07.00"},
                                   {"hl", "en"}, {"gl", "US"}};
  auto data = Post(session.settings,
                   "search?prettyPrint=false&fields=contents/sectionListRenderer/contents/"
                   "itemSectionRenderer/contents/videoWithContextRenderer(videoId,headline,"
                   "shortBylineText,lengthText)", request);
  std::vector<SearchResult> rows;
  for (auto& group : data["contents"]["sectionListRenderer"]["contents"])
    for (auto& row : group["itemSectionRenderer"]["contents"])
    {
      auto& item = row["videoWithContextRenderer"];
      if (!item.is_object() || !item["headline"].is_object() || !item["lengthText"].is_object())
        continue;
      Video video{item.value("videoId", std::string{}), Text(item["headline"]), {}};
      if (item["shortBylineText"].is_object())
        video.author = Text(item["shortBylineText"]);
      auto length = Text(item["lengthText"]);
      if (video.Valid() && length.size() <= 12 && length.find_first_not_of("0123456789:") == length.npos &&
          std::none_of(rows.begin(), rows.end(), [&](auto& r) { return r.id == video.id; }))
        rows.push_back({std::move(video.id), std::move(video.title), std::move(video.author), length});
      if (rows.size() >= 25)
        return rows;
    }
  return rows;
}

namespace
{
bool Play(const SearchResult& video)
{
  Prepared prepared;
  if (!UI::Run("YouTube", "Opening video...", [&](const auto& cancelled, auto& progress) {
        prepared = Prepare(video.id, &cancelled);
        progress = 100;
      }))
    return false;
  if (Start(std::move(prepared)))
    return true;
  UI::Notice("YouTube", "Could not open this stream.");
  return false;
}

constexpr char prefix[] = "http://youtube.invalid/";
} // namespace

Prepared Prepare(const std::string& id, const std::atomic<bool>* cancelled)
{
  auto session = std::make_shared<Session>();
  std::string title;
  auto formats = Player(session->settings, id, title);
  if (cancelled && *cancelled)
    return {};
  return {id, Invidious::Label(std::move(title)),
          std::make_shared<Playback>(std::move(session), formats)};
}

std::string CurrentId(const std::string& path)
{
  if (!path.starts_with(prefix) || !path.ends_with(".mp4") || path.size() != sizeof(prefix) - 1 + 15)
    return {};
  return path.substr(sizeof(prefix) - 1, 11);
}

bool Start(Prepared video)
{
  const std::string path = prefix + video.id + ".mp4";
  CFileItem item(path, false);
  item.SetLabel(video.title);
  {
    std::lock_guard guard(lock);
    pendingPath = path;
    pending = std::move(video.stream);
  }
  if (g_application.PlayFile(item, ""))
    return true;
  Acquire(path);
  return false;
}

std::shared_ptr<Stream> Acquire(const std::string& path)
{
  std::lock_guard guard(lock);
  if (pendingPath != path)
    return {};
  pendingPath.clear();
  return std::move(pending);
}

void Browse()
{
  std::string query;
  while (CGUIKeyboardFactory::ShowAndGetInput(query, CVariant{"Search YouTube"}, false) &&
         !query.empty())
  {
    if (query.size() > 200)
    {
      UI::Notice("YouTube", "Try a shorter search.");
      continue;
    }
    std::vector<SearchResult> results;
    if (!UI::Run("YouTube", "Searching YouTube...", [&](const auto&, auto&) {
          results = FindVideos(query);
        }))
      return;
    if (results.empty())
    {
      UI::Notice("YouTube", "No videos found.");
      continue;
    }
    std::vector<std::string> rows;
    for (const auto& r : results)
      rows.push_back(r.duration + "   " + r.title + "  -  " + r.channel);
    rows.emplace_back("New search");
    int selected = 0;
    for (;;)
    {
      selected = UI::Choose("YouTube  /  " + Invidious::Label(query), rows, selected);
      if (selected < 0)
        return;
      if (size_t(selected) == results.size())
        break;
      if (Play(results[selected]))
        return;
    }
  }
}
} // namespace KODI::Xbox::YouTube
