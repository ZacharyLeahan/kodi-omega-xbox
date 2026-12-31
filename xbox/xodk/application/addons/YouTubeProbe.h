// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "YouTubeFragments.h"
#include <array>
#include <atomic>
#include <chrono>
#include <nlohmann/json.hpp>
#include <xodk/network/tls.hpp>

namespace KODI::Xbox::YouTube
{
namespace tls = xodk::network::tls;

inline void Check(tls::Result rc)
{
  if (rc != tls::Result::SUCCESS)
    throw std::runtime_error(tls::DescribeResult(rc));
}

// Endpoint and client profile choices informed by FourthTube 347690c.
// Only send queries and selected IDs. Never log signed media URLs.
inline nlohmann::json Post(const tls::ClientSettings& settings, const std::string& endpoint,
                           const nlohmann::json& payload)
{
  auto body = payload.dump();
  const std::string request =
      "POST /youtubei/v1/" + endpoint +
      " HTTP/1.0\r\nHost: m.youtube.com\r\nUser-Agent: Kodi-Xbox-Omega/1.0\r\n"
      "Connection: close\r\nAccept-Encoding: identity\r\nContent-Type: application/json\r\n"
      "Content-Length: " + std::to_string(body.size()) + "\r\n\r\n" + body;
  tls::Connection connection;
  Check(tls::Connect(connection, "m.youtube.com", 443, settings));
  Check(tls::Send(connection, request));
  std::array<std::byte, 4096> buffer;
  std::string data;
  auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(20);
  for (;;)
  {
    size_t got = 0;
    auto rc = tls::Receive(connection, buffer, &got);
    if (rc == tls::Result::CLOSED)
      break;
    Check(rc);
    if (!got || data.size() + got > 128 * 1024 || std::chrono::steady_clock::now() > deadline)
      throw std::runtime_error("Player response exceeded limits.");
    data.append(reinterpret_cast<const char*>(buffer.data()), got);
  }
  auto split = data.find("\r\n\r\n");
  if (split == data.npos || split < 12 || !data.starts_with("HTTP/1.") || data.substr(9, 3) != "200")
    throw std::runtime_error("Player request failed.");
  auto response = nlohmann::json::parse(data.begin() + split + 4, data.end(), nullptr, false);
  if (!response.is_object())
    throw std::runtime_error("Invalid YouTube response.");
  return response;
}

struct Session
{
  tls::CertificateAuthorities authorities;
  tls::ClientSettings settings;
  Session()
  {
    auto rc = tls::LoadCertificateAuthorities(authorities, "Q:\\ca_bundle.pem");
    if (rc == tls::Result::FILE_UNREADABLE)
      rc = tls::LoadCertificateAuthorities(authorities, tls::DISC_CA_BUNDLE_PATH);
    Check(rc);
    settings.authorities = &authorities;
    settings.timeout = std::chrono::seconds(8);
    settings.validityDates = tls::ValidityDates::ALWAYS_CHECK;
  }
};

inline nlohmann::json Player(const tls::ClientSettings& settings, const std::string& id, std::string& title)
{
  nlohmann::json request;
  request["videoId"] = id;
  request["context"]["client"] = {{"clientName", "IOS_PRODUCER"}, {"clientVersion", "0.147.945"},
                                   {"hl", "en"}, {"gl", "US"}};
  auto response = Post(settings, "player?prettyPrint=false&fields=playabilityStatus(status),"
      "videoDetails(videoId,title),streamingData(adaptiveFormats(itag,mimeType,width,height,fps,contentLength,url))",
      request);
  if (response["playabilityStatus"]["status"] != "OK" || response["videoDetails"]["videoId"] != id)
    throw std::runtime_error("This video is unavailable.");
  title = response["videoDetails"].value("title", id);
  return response["streamingData"]["adaptiveFormats"];
}

struct Source
{
  std::string url;
  size_t size;
};

inline Source Select(const nlohmann::json& formats, int tag, const char* mime, size_t limit)
{
  for (const auto& format : formats)
  {
    if (format.value("itag", 0) != tag || !format.value("mimeType", std::string{}).starts_with(mime))
      continue;
    auto url = format.value("url", std::string{});
    auto length = format.value("contentLength", std::string{});
    auto slash = url.find('/', 8);
    if (!url.starts_with("https://") || slash == url.npos || url.size() > 8192 ||
        !url.substr(8, slash - 8).ends_with(".googlevideo.com") ||
        url.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789.-", 8) != slash ||
        !url.substr(slash).starts_with("/videoplayback?") ||
        url.find_first_of(" \r\n\t\\@#\0", 0, 8) != url.npos ||
        length.empty() || length.size() > 9 || length.find_first_not_of("0123456789") != length.npos)
      continue;
    size_t size = std::stoul(length);
    if (size > 0 && size <= limit)
      return {std::move(url), size};
  }
  throw std::runtime_error("No supported 240p video and AAC audio for this selection.");
}

inline std::string Range(const Source& track, const tls::ClientSettings& settings,
                         size_t offset, size_t count)
{
  if (!count || offset >= track.size || count > track.size - offset)
    throw std::runtime_error("Invalid track range.");
  auto interval = std::to_string(offset) + "-" + std::to_string(offset + count - 1);
  auto range = "bytes=" + interval;
  const tls::HttpHeader headers[] = {{"User-Agent", "Kodi-Xbox-Omega/1.0"}, {"Range", range}};
  tls::HttpRequestOptions request;
  request.headers = headers;
  request.mostRedirects = 0;
  tls::HttpResponse response;
  Check(tls::HttpsGet(track.url.c_str(), settings, request, &response, count));
  if (response.status != 206 || response.body.size() != count ||
      response.headers.find("bytes " + interval + "/" + std::to_string(track.size)) == std::string::npos)
    throw std::runtime_error("Unexpected range response, HTTP " + std::to_string(response.status));
  return std::move(response.body);
}
} // namespace KODI::Xbox::YouTube
