// SPDX-License-Identifier: GPL-2.0-or-later
#include "../../../../port/xbmc/platform/xbox/filesystem/InsigniaActivity.h"

#include <cassert>
#include <fstream>
#include <iostream>

using namespace KODI::Xbox::Insignia;

int main(int argc, char** argv)
{
  assert(!Find(0) && !Find(0xffffffff));
  uint32_t previous = 0;
  for (const auto& game : games)
  {
    assert(game.id > previous && Find(game.id) == &game);
    previous = game.id;
  }
  assert(std::string(Features(*Find(0x4D530064))) == "Insignia / Insignia matchmaking");
  assert(std::string(Features(*Find(0x4D53004A))) == "Insignia");
  const auto rows = ParseActivity(R"([
    {"hex_id":"4d530064","active_user_count":10},
    {"hex_id":"4D53004A","active_user_count":0},
    {"hex_id":"fffe07d1","active_user_count":42},
    {"hex_id":"4D530064","active_user_count":-1},
    {"hex_id":"4D530064","active_user_count":null},
    {"hex_id":"4D530064","active_user_count":"5"},
    {"hex_id":"4D530064","active_user_count":4294967296},
    {"hex_id":"4D530064extra","active_user_count":7}
  ])");
  assert(rows.size() == 2 && rows[0].id == 0x4D530064 && rows[0].title == "Halo 2");
  assert(rows[0].active == 10 && rows[1].active == 0);
  assert(ParseActivity("<html>offline</html>").empty());
  auto info = ParseDetails(R"({"online_count":11,"match_sessions_count":0,
    "front_cover_url":"https://r2-cdn.insignia.live/cover.jpeg",
    "icon_url":"https://r2-cdn.insignia.live.example.org/icon.png"})");
  assert(info.online == 11 && info.sessions == 0 && !info.front.empty() && info.icon.empty());
  assert(!ParseDetails("bad").online && !ParseDetails("{}").sessions);
  if (argc == 2)
  {
    std::ifstream file(argv[1]);
    const std::string body((std::istreambuf_iterator<char>(file)), {});
    const auto entries = ParseActivity(body);
    assert(!entries.empty());
    std::cout << entries.size() << " known titles" << std::endl;
  }
}
