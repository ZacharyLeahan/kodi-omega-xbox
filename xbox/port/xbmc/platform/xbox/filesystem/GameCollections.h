// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace GameCollections
{
enum Kind { All, Couch, Online, Continue, Never, Most, Recent, Count };
inline constexpr const char* labels[Count] = {"All games", "Couch multiplayer", "Online now",
                                             "Continue playing", "Never played", "Most played",
                                             "Recently added"};
inline constexpr const char* keys[Count] = {"all", "couch_multiplayer", "online_now",
                                           "continue_playing", "never_played", "most_played",
                                           "recently_added"};

// Match a whole local feature, never a substring of an online or System Link label.
inline bool CouchLabel(std::string label, bool playerField = false)
{
  std::string s;
  for (char c : label)
    if (c != ' ' && c != '\t' && c != ':')
      s += c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c;
  if (s == "localmultiplayer" || s == "localco-op" || s == "localcoop" ||
      s == "splitscreen" || s == "split-screen")
    return true;
  for (const char* prefix : {"localplayers", "players"})
  {
    if (s.find(prefix) == 0)
    {
      s.erase(0, std::string(prefix).size());
      playerField = true;
      break;
    }
  }
  if (s.size() > 7 && s.compare(s.size() - 7, 7, "players") == 0)
  {
    s.resize(s.size() - 7);
    playerField = true;
  }
  if (!playerField)
    return false;
  if (s.size() == 3 && s[0] >= '1' && s[0] <= s[2] && s[1] == '-')
    s.erase(0, 2);
  return s.size() == 1 && s[0] >= '2' && s[0] <= '4';
}
} // namespace GameCollections

using WallFields = std::array<std::vector<std::string>, 12>;
struct WallFilters : WallFields
{
  static constexpr size_t fieldCount = std::tuple_size_v<WallFields>;
  GameCollections::Kind collection{GameCollections::All};
  std::vector<uint32_t> titleIds;
};
