// SPDX-License-Identifier: GPL-2.0-or-later
#include "Invidious.h"
#include "InvidiousApi.h"
#include "YouTubeProbe.h"
#include "AddonUI.h"
#include "AtomicFile.h"
#include "LanHttp.h"
#include "FileItem.h"
#include "URL.h"
#include "application/Application.h"
#include "filesystem/SpecialProtocol.h"
#include "guilib/GUIKeyboardFactory.h"
#include "utils/Variant.h"
#include <mutex>

namespace KODI::Xbox::Invidious
{
namespace
{
namespace UI = AddonUI;
constexpr char config[] = "invidious-server.txt";
constexpr char name[] = "YouTube";
struct Server
{
  std::string host;
  int port{3000};
  std::string Address() const { return host + ":" + std::to_string(port); }
  std::string Header() const { return {}; }
  std::string Get(const std::string& path) const
  {
    return LanHttp::Receive(*this, "/api/v1/" + path, "", false, "Invidious");
  }
};

std::mutex lock;
Server active;
std::string key, profile, target;

bool Configure(Server& server)
{
  std::string value = server.host.empty() ? "" : server.Address();
  if (!CGUIKeyboardFactory::ShowAndGetInput(value, CVariant{"Invidious LAN address (HTTP, IP:port)"}, false))
    return false;
  Server next;
  if (!LanHttp::Endpoint(value, next))
  {
    UI::Notice(name, "Enter a private address such as 192.168.1.10:3000.");
    return false;
  }
  if (!AtomicFile::WriteAtomic(CSpecialProtocol::TranslatePath(std::string("special://profile/") + config),
                               next.Address()))
    UI::Notice(name, "Could not remember this server.");
  server = next;
  return true;
}

bool Play(const Server& server, const Video& video)
{
  std::string path;
  if (!UI::Run(name, "Opening video...", [&](const auto&, auto&) {
        path = Stream(server.Get("videos/" + video.id + "?local=true&fields=formatStreams"),
                      "http://" + server.Address());
      }))
    return false;
  if (path.empty())
  {
    UI::Notice(name, "No progressive MP4 up to 360p. Check that the instance proxies video on its LAN address.");
    return false;
  }
  auto file = video.id + ".mp4";
  {
    std::lock_guard guard(lock);
    active = server;
    profile = CSpecialProtocol::TranslatePath("special://profile/");
    key = file;
    target = std::move(path);
  }
  CFileItem item("http://invidious.invalid/" + file, false);
  item.SetLabel(video.title);
  if (g_application.PlayFile(item, ""))
    return true;
  UI::Notice(name, "Could not start this MP4. The proxy must support byte ranges.");
  return false;
}
} // namespace

bool Resolve(const std::string& file, std::string& host, int& port, std::string& path)
{
  std::lock_guard guard(lock);
  if (file != key || target.empty() || profile != CSpecialProtocol::TranslatePath("special://profile/"))
    return false;
  host = active.host;
  port = active.port;
  path = target;
  return true;
}

// Local diagnostic only. One public speech clip, no proxy, credentials or URL rewriting.
void DirectProbe()
{
  const std::string title = "YouTube - Me at the zoo";
  const std::string file = "Z:\\omega-yt-probe.mp4";
  namespace YT = KODI::Xbox::YouTube;
  namespace tls = xodk::network::tls;
  std::string stage = "YouTube player";
  if (!UI::Run(title, "Loading directly from YouTube...", [&](const auto& cancelled, auto& progress) {
    try
    {
      tls::CertificateAuthorities ca;
      auto rc = tls::LoadCertificateAuthorities(ca, "Q:\\ca_bundle.pem");
      if (rc == tls::Result::FILE_UNREADABLE)
        rc = tls::LoadCertificateAuthorities(ca, tls::DISC_CA_BUNDLE_PATH);
      YT::Check(rc);
      tls::ClientSettings settings;
      settings.authorities = &ca;
      settings.timeout = std::chrono::seconds(10);
      settings.validityDates = tls::ValidityDates::ALWAYS_CHECK;
      auto formats = YT::Player(settings);
      auto video = YT::Select(formats, 133, "video/mp4; codecs=\"avc1.", 3 * 1024 * 1024);
      auto audio = YT::Select(formats, 140, "audio/mp4; codecs=\"mp4a.", 1024 * 1024);
      progress = 5;
      const auto total = video.size + audio.size;
      stage = "YouTube video";
      auto picture = YT::Fetch(video, settings, cancelled, progress, 0, total);
      if (cancelled) return;
      stage = "YouTube audio";
      auto sound = YT::Fetch(audio, settings, cancelled, progress, video.size, total);
      if (cancelled) return;
      stage = "Preparing playback";
      auto movie = YT::Fragments::Join(picture, sound);
      if (!cancelled && !AtomicFile::WriteAtomic(file, movie))
        throw std::runtime_error("Temporary storage failed.");
      progress = 100;
    }
    catch (const std::exception& e)
    {
      throw std::runtime_error(stage + " - " + e.what());
    }
  })) return;
  CFileItem clip(file,false);
  clip.SetLabel(title);
  if (!g_application.PlayFile(clip,"")) UI::Notice(title,"Player rejected the MP4.");
}

void Browse()
{
  Server server;
  if (!LanHttp::Endpoint(UI::ReadProfile(config, 64), server) && !Configure(server))
    return;
  std::string query;
  int choice = 0;
  for (;;)
  {
    choice = UI::Choose(name, {"Search", "Trending", "Popular", "Change Invidious server"}, choice);
    if (choice < 0)
      return;
    if (choice == 3)
    {
      Configure(server);
      choice = 0;
      continue;
    }
    if (choice == 0 && (!CGUIKeyboardFactory::ShowAndGetInput(query, CVariant{"Search YouTube"}, false) ||
                        query.empty() || query.size() > 200))
      continue;
    int page = 1;
    for (;;)
    {
      std::string path;
      if (choice == 0)
        path = "search?type=video&q=" + CURL::Encode(query) + "&page=" + std::to_string(page) + "&";
      else
        path = choice == 1 ? "trending?region=US&" : "popular?";
      path += "fields=videoId,title,author";
      std::vector<Video> videos;
      if (!UI::Run(name, "Finding videos...", [&](const auto&, auto&) { videos = Videos(server.Get(path)); }))
        break;
      if (videos.empty())
      {
        UI::Notice(name, "No videos found.");
        break;
      }
      std::vector<std::string> rows;
      for (const auto& video : videos)
        rows.push_back(video.title + (video.author.empty() ? "" : "  -  " + video.author));
      if (choice == 0)
        rows.emplace_back("Next page");
      int selected = 0;
      for (;;)
      {
        selected = UI::Choose(name, rows, selected);
        if (selected < 0 || static_cast<size_t>(selected) == videos.size())
          break;
        if (Play(server, videos[selected]))
          return;
      }
      if (selected < 0)
        break;
      ++page;
    }
  }
}
} // namespace KODI::Xbox::Invidious

int BrowseInvidious(const std::vector<std::string>&)
{
  try
  {
    KODI::Xbox::Invidious::DirectProbe();
  }
  catch (const std::exception& e)
  {
    KODI::Xbox::AddonUI::Notice("YouTube", e.what());
  }
  return 0;
}
