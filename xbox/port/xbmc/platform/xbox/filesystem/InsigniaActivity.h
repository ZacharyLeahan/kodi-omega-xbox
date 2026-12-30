// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "Insignia.h"

#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace KODI::Xbox::Insignia
{
struct Entry
{
  std::string title;
  std::string detail;
  uint32_t id{};
};

inline std::string_view Between(std::string_view text, std::string_view start, std::string_view end)
{
  const auto pos = text.find(start);
  if (pos == text.npos)
    return {};
  text.remove_prefix(pos + start.size());
  const auto stop = text.find(end);
  return stop == text.npos ? std::string_view{} : text.substr(0, stop);
}

inline std::string Count(std::string_view row, std::string_view suffix)
{
  const auto end = row.find(suffix);
  if (end == row.npos)
    return {};
  const auto start = row.rfind('>', end);
  if (start == row.npos || end <= start + 1 || end - start > 8)
    return {};
  const auto number = row.substr(start + 1, end - start - 1);
  return number.find_first_not_of("0123456789") == row.npos ? std::string(number) : "";
}

inline std::string PlainText(std::string_view text)
{
  if (text.size() > 180 || text.find_first_of("[]<>") != text.npos)
    return {};
  std::string value(text);
  for (auto pair : {std::pair{"&amp;", "&"}, {"&#039;", "'"}, {"&quot;", "\""}})
  {
    size_t pos = 0;
    while ((pos = value.find(pair.first, pos)) != value.npos)
      value.replace(pos++, std::string_view(pair.first).size(), pair.second);
  }
  return value;
}

// The public homepage has both desktop and mobile copies. Only the mobile
// articles carry explicit units alongside each number. Ignore the popular list.
inline std::vector<Entry> ParseActivity(std::string_view page)
{
  std::vector<Entry> entries;
  auto gamesSection = Between(page, "id=\"games\"", "</section>");
  if (gamesSection.find("Active Games") == page.npos)
    throw std::runtime_error("Insignia activity is unavailable. Offline game filters still work.");
  while (entries.size() < 256)
  {
    const auto row = Between(gamesSection, "<article", "</article>");
    if (row.empty())
      break;
    gamesSection.remove_prefix(gamesSection.find("</article>") + 10);
    const auto id = Between(row, "</span><span>", "</span>");
    const auto online = Count(row, " online</span>");
    if (id.size() != 8 || id.find_first_not_of("0123456789ABCDEF") != id.npos || online.empty())
      continue;
    uint32_t key = 0;
    for (char c : id)
      key = key * 16 + (c <= '9' ? c - '0' : c - 'A' + 10);
    const auto* game = Find(key);
    const auto players = Count(row, " in public sessions</span>");
    const auto playing = Count(row, " in game</span>");
    std::string detail = online + " online";
    if (!players.empty())
      detail += " / " + players + " in public sessions";
    else if (!playing.empty())
      detail += " / " + playing + " in game";
    entries.push_back({game ? game->name : std::string(id), detail, key});
  }
  if (entries.empty())
    entries.push_back({"Insignia", "No live counts available"});
  auto events = Between(page, "id=\"events\"", "</section>");
  for (int i = 0; i < 10; ++i)
  {
    const auto link = events.find("data-event-open=");
    if (link == events.npos)
      break;
    events.remove_prefix(link);
    const auto event = events.substr(0, events.find("</li>"));
    const auto name = PlainText(Between(event, ">", "</a>"));
    const auto utc = Between(event, "datetime=\"", "\"");
    if (!name.empty() && utc.size() == 25 && utc.substr(19) == "+00:00")
    {
      const auto stamp = PlainText(utc.substr(0, 16));
      if (!stamp.empty())
        entries.push_back({name, stamp.substr(0, 10) + " " + stamp.substr(11) + " UTC"});
    }
    events.remove_prefix(event.size());
  }
  return entries;
}
} // namespace KODI::Xbox::Insignia
