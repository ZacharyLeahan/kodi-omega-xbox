// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "Insignia.h"
#include <nlohmann/json.hpp>
#include <cstdlib>
#include <optional>
#include <string>
#include <vector>

namespace KODI::Xbox::Insignia
{
inline constexpr char Titles[] = "https://insignia.live/api/v2/titles";

struct Entry
{
  uint32_t id;
  std::string title;
  int active;
  std::string detail;
};

struct Details
{
  std::optional<int> online;
  std::optional<int> sessions;
  std::string front;
  std::string icon;
};

inline std::optional<int> Count(const nlohmann::json& row, const char* key)
{
  auto it = row.find(key);
  if (it == row.end() || !it->is_number_integer() || *it < 0 || *it > 2147483647)
    return {};
  return it->get<int>();
}

inline std::vector<Entry> ParseActivity(const std::string& body)
{
  std::vector<Entry> entries;
  const auto rows = nlohmann::json::parse(body, nullptr, false);
  if (!rows.is_array())
    return entries;
  for (const auto& row : rows)
  {
    const auto count = Count(row, "active_user_count");
    if (!count || !row.contains("hex_id") || !row["hex_id"].is_string())
      continue;
    const auto hex = row["hex_id"].get<std::string>();
    if (hex.size() != 8 || hex.find_first_not_of("0123456789abcdefABCDEF") != std::string::npos)
      continue;
    // Only known game certificates qualify. The API also includes dashboards.
    const auto* game = Find(static_cast<uint32_t>(std::strtoul(hex.c_str(), nullptr, 16)));
    if (game)
      entries.push_back({game->id, game->name, *count, std::to_string(*count) + " active"});
  }
  return entries;
}

inline std::string Artwork(const nlohmann::json& row, const char* key)
{
  const auto it = row.find(key);
  if (it == row.end() || !it->is_string())
    return {};
  const auto url = it->get<std::string>();
  constexpr char prefix[] = "https://r2-cdn.insignia.live/";
  if (url.compare(0, sizeof(prefix) - 1, prefix) || url.size() > 256 ||
      url.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.",
                            sizeof(prefix) - 1) != std::string::npos)
    return {};
  return url;
}

inline Details ParseDetails(const std::string& body)
{
  const auto row = nlohmann::json::parse(body, nullptr, false);
  if (!row.is_object())
    return {};
  return {Count(row, "online_count"), Count(row, "match_sessions_count"),
          Artwork(row, "front_cover_url"), Artwork(row, "icon_url")};
}
} // namespace KODI::Xbox::Insignia
