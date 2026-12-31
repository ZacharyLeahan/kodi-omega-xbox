// SPDX-License-Identifier: GPL-2.0-or-later
#include "YouTubeStream.h"
#include "YouTubeProbe.h"
#include "AddonUI.h"
#include "AtomicFile.h"
#include "InvidiousApi.h"
#include "filesystem/DirectoryCache.h"
#include "filesystem/File.h"
#include "filesystem/SpecialProtocol.h"
#include <algorithm>

namespace KODI::Xbox::YouTube
{
namespace
{
using Json = nlohmann::json;
constexpr char profileFile[] = "youtube-channels.json";
constexpr size_t maxChannels = 12;
unsigned revision{}; // Profile writes and revision checks are serialized on the GUI thread.
constexpr char tabs[] = "contents/singleColumnBrowseResultsRenderer/tabs/tabRenderer";
constexpr char videoFields[] = "videoWithContextRenderer(videoId,headline,shortBylineText,lengthText)";

std::string Text(const nlohmann::json& field)
{
  auto result = field.value("simpleText", std::string{});
  if (field.contains("runs"))
    for (const auto& item : field["runs"])
      result += item.value("text", std::string{});
  return result;
}

Json Request(Session& session, const std::string& endpoint, const std::string& fields, Json body)
{
  body["context"]["client"] = {{"clientName", "MWEB"}, {"clientVersion", "2.20241202.07.00"},
                               {"hl", "en"}, {"gl", "US"}};
  return Post(session.settings, endpoint + "?prettyPrint=false&fields=" + fields, body);
}

// Only walk the masked renderer tree. Ignore Shorts, live cards and duplicate IDs.
void Collect(Json& node, Videos& rows, const Channel& owner = {}, unsigned depth = 0)
{
  if (!node.is_structured() || rows.size() >= 25 || depth > 24)
    return;
  const bool card = node.contains("videoCardRenderer");
  if (!card && !node.contains("videoWithContextRenderer"))
  {
    for (auto& child : node)
      Collect(child, rows, owner, depth + 1);
    return;
  }
  auto& item = node[card ? "videoCardRenderer" : "videoWithContextRenderer"];
  const char* title = card ? "title" : "headline";
  if (!item.is_object() || !item[title].is_object() || !item["lengthText"].is_object())
    return;
  Channel channel = owner;
  auto& byline = item[card ? "bylineText" : "shortBylineText"];
  if (channel.id.empty() && byline.is_object())
  {
    channel.name = Text(byline);
    for (auto& run : byline["runs"])
    {
      auto& endpoint = run["navigationEndpoint"]["browseEndpoint"];
      if (endpoint.is_object())
        channel.id = endpoint.value("browseId", "");
      if (ValidChannel(channel.id))
        break;
      channel.id.clear();
    }
  }
  Invidious::Video video{item.value("videoId", ""), Text(item[title]), channel.name};
  auto length = Text(item["lengthText"]);
  if (video.Valid() && !length.empty() && length.size() <= 12 &&
      length.find_first_not_of("0123456789:") == length.npos &&
      std::none_of(rows.begin(), rows.end(), [&](auto& r) { return r.id == video.id; }))
    rows.push_back({video.id, video.title, video.author, length, channel.id});
}

Videos Parse(Json page, const Channel& owner = {})
{
  Videos videos;
  Collect(page, videos, owner);
  return videos;
}

std::string ChannelPath()
{
  return CSpecialProtocol::TranslatePath(std::string("special://profile/") + profileFile);
}
} // namespace

bool ValidChannel(const std::string& id)
{
  return id.size() == 24 && id.starts_with("UC") && id.find_first_not_of(
      "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-") == id.npos;
}

unsigned SubscriptionRevision() { return revision; }

Channels Subscriptions()
{
  if (!XFILE::CFile::Exists(ChannelPath()))
    return {{"UCjFaPUcJU1vwk193mnW_w1w", "Modern Vintage Gamer"},
            {"UC4CsqctrGOn4NTz09sAhXwQ", "Macho Nacho Productions"}};
  auto data = Json::parse(AddonUI::ReadProfile(profileFile), nullptr, false);
  if (!data.is_array() || data.size() > maxChannels)
    throw std::runtime_error("Cannot read YouTube subscriptions.");
  Channels channels;
  for (auto& entry : data)
  {
    if (!entry.is_object() || !entry["channel_id"].is_string() || !ValidChannel(entry["channel_id"]) ||
        !entry["channel"].is_string() || entry["channel"].get_ref<const std::string&>().size() > 768)
      throw std::runtime_error("Invalid YouTube subscription.");
    channels.push_back({entry["channel_id"], Invidious::Label(entry["channel"])});
  }
  return channels;
}

void SetSubscription(Channel channel, bool enabled)
{
  auto channels = Subscriptions();
  auto found = std::find_if(channels.begin(), channels.end(),
                            [&](auto& c) { return c.id == channel.id; });
  if (!ValidChannel(channel.id) || (enabled && channel.name.empty()))
    throw std::runtime_error("Invalid YouTube channel.");
  if (enabled == (found != channels.end()))
    return;
  if (!enabled)
    channels.erase(found);
  else if (channels.size() < maxChannels)
    channels.push_back(channel);
  else
    throw std::runtime_error("Unsubscribe from a channel first (12 maximum).");
  Json data = Json::array();
  for (auto& c : channels)
    data.push_back({{"channel_id", c.id}, {"channel", c.name}});
  if (!AtomicFile::WriteAtomic(ChannelPath(), data.dump()))
    throw std::runtime_error("Cannot save YouTube subscriptions.");
  g_directoryCache.ClearFile(ChannelPath());
  ++revision;
}

Videos FindVideos(const std::string& query)
{
  Session session;
  return Parse(Request(session, "search", std::string("contents/sectionListRenderer/contents/"
                       "itemSectionRenderer/contents/") + videoFields, {{"query", query}}));
}

Videos Gaming()
{
  Session session;
  return Parse(Request(session, "browse", std::string(tabs) +
      "/content/sectionListRenderer/contents/itemSectionRenderer/contents/"
      "horizontalCardListRenderer/cards/videoCardRenderer(videoId,title,bylineText,lengthText)",
      {{"browseId", "UCOpNcN46UbXVtpKMrmU4Abg"}}));
}

Videos Related(const std::string& id)
{
  Session session;
  return Parse(Request(session, "next", std::string("contents/singleColumnWatchNextResults/"
      "results/results/contents/itemSectionRenderer/contents/") + videoFields, {{"videoId", id}}));
}

Videos Uploads(Channel& channel)
{
  if (!ValidChannel(channel.id))
    throw std::runtime_error("Channel unavailable.");
  Session session;
  auto page = Request(session, "browse", std::string(tabs) +
      "(title,endpoint/browseEndpoint/params),metadata/channelMetadataRenderer(title,externalId)",
      {{"browseId", channel.id}});
  auto& meta = page["metadata"]["channelMetadataRenderer"];
  if (!meta.is_object() || meta.value("externalId", "") != channel.id)
    throw std::runtime_error("Cannot verify this channel.");
  channel.name = Invidious::Label(meta.value("title", ""));
  if (channel.name.empty() || channel.name.size() > 768)
    throw std::runtime_error("Missing channel name.");
  for (auto& tab : page["contents"]["singleColumnBrowseResultsRenderer"]["tabs"])
  {
    auto& info = tab["tabRenderer"];
    if (!info.is_object() || info.value("title", "") != "Videos")
      continue;
    auto& params = info["endpoint"]["browseEndpoint"]["params"];
    if (params.is_string())
      return Parse(Request(session, "browse", std::string(tabs) +
          "/content/richGridRenderer/contents/richItemRenderer/content/" + videoFields,
          {{"browseId", channel.id}, {"params", params}}), channel);
  }
  throw std::runtime_error("No Videos tab on this channel.");
}

Videos Feed(const Channels& channels, const std::atomic<bool>* cancelled)
{
  std::vector<Videos> pages;
  for (auto channel : channels)
  {
    if (cancelled && *cancelled)
      return {};
    try
    {
      pages.emplace_back(Uploads(channel));
    }
    catch (const std::exception&)
    {
      // A removed channel should not prevent browsing the remaining subscriptions.
    }
  }
  if (pages.empty() && !channels.empty())
    throw std::runtime_error("Channel uploads unavailable.");
  Videos result;
  for (size_t i = 0; i < 25; ++i)
    for (auto& page : pages)
      if (page.size() > i && std::none_of(result.begin(), result.end(),
          [&](auto& r) { return r.id == page[i].id; }))
      {
        result.push_back(page[i]);
        if (result.size() == 25)
          return result;
      }
  return result;
}
} // namespace KODI::Xbox::YouTube
