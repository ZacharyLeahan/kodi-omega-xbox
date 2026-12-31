// SPDX-License-Identifier: GPL-2.0-or-later
// Workflow reference: antonic901/plugin.video.invidious (3940c66).
#pragma once
#include <nlohmann/json.hpp>
#include <stdexcept>
#include <vector>

namespace KODI::Xbox::Invidious
{
inline std::string Label(std::string text)
{
  for (char& c : text)
    if (static_cast<unsigned char>(c) < 32 || c == '[' || c == ']')
      c = ' ';
  return text;
}

struct Video
{
  static constexpr bool root = true;
  std::string id, title, author;
  std::string* Field(const std::string& key)
  {
    if (key == "videoId") return &id;
    if (key == "title") return &title;
    if (key == "author") return &author;
    return nullptr;
  }
  bool Valid()
  {
    if (id.size() != 11 || id.find_first_not_of(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-") != id.npos ||
        title.empty() || title.size() > 768 || author.size() > 768)
      return false;
    title = Label(std::move(title));
    author = Label(std::move(author));
    return true;
  }
};

// Read either a top-level result list or the formatStreams array inside
// a video response. Ignore extra fields without allocating the entire response.
template<class Row>
struct Reader final : nlohmann::json_sax<nlohmann::json>
{
  std::vector<Row> rows;
  Row current;
  std::string* field{};
  int depth{}, level{};
  bool pending{}, found{};

  bool start_array(size_t) override
  {
    if ((depth == 0 && Row::root) || (depth == 1 && pending))
    {
      level = depth + 1;
      found = true;
    }
    pending = false;
    field = nullptr;
    return ++depth <= 32;
  }
  bool end_array() override
  {
    if (depth-- == level)
      level = 0;
    return true;
  }
  bool start_object(size_t) override
  {
    pending = false;
    field = nullptr;
    if (level && depth == level)
      current = {};
    return ++depth <= 32;
  }
  bool end_object() override
  {
    if (--depth == level && level && rows.size() < 50 && current.Valid())
      rows.push_back(std::move(current));
    return true;
  }
  bool key(std::string& k) override
  {
    pending = !Row::root && depth == 1 && k == "formatStreams";
    field = level && depth == level + 1 ? current.Field(k) : nullptr;
    return true;
  }
  bool string(std::string& s) override
  {
    if (field)
      *field = s;
    return true;
  }
  bool null() override { return true; }
  bool boolean(bool) override { return true; }
  bool number_integer(typename nlohmann::json::number_integer_t) override { return true; }
  bool number_unsigned(typename nlohmann::json::number_unsigned_t) override { return true; }
  bool number_float(double, const std::string&) override { return true; }
  bool binary(nlohmann::json::binary_t&) override { return true; }
  bool parse_error(size_t, const std::string&, const nlohmann::detail::exception&) override { return false; }
};

inline std::vector<Video> Videos(const std::string& data)
{
  Reader<Video> list;
  list.rows.reserve(24);
  if (!nlohmann::json::sax_parse(data, &list) || !list.found)
    throw std::runtime_error("This server did not return a video list.");
  return std::move(list.rows);
}

struct Format
{
  static constexpr bool root = false;
  std::string height, type, url;
  std::string* Field(const std::string& key)
  {
    if (key == "resolution") return &height;
    if (key == "type") return &type;
    if (key == "url") return &url;
    return nullptr;
  }
  bool Valid() const
  {
    return (type == "video/mp4" || type.starts_with("video/mp4;")) && url.size() <= 8192 &&
           url.find_first_of(" \r\n\t\\#\0", 0, 7) == url.npos;
  }
};

// Keep signed URLs out of the database. Only the configured LAN proxy
// can supply media, even if a response links to another origin.
inline std::string Stream(const std::string& data, const std::string& origin)
{
  Reader<Format> formats;
  formats.rows.reserve(4);
  if (!nlohmann::json::sax_parse(data, &formats))
    return {};
  for (auto height : {"360p", "240p", "144p"})
    for (auto& stream : formats.rows)
    {
      if (stream.height != height)
        continue;
      auto& url = stream.url;
      if (url.starts_with(origin + "/"))
        url.erase(0, origin.size());
      if (url.starts_with("/videoplayback?") && url.size() > 15)
        return std::move(url);
    }
  return {};
}
}
