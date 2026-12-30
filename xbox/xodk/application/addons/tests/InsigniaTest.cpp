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
  const auto rows = ParseActivity(R"(
    <section id="events"><li><a data-event-open="1">A &amp; B</a>
    <time datetime="2026-12-31T03:00:00+00:00"></time></li></section>
    <section id="games"><h2>Active Games</h2>
    <article><span>MS-100</span><span>4D530064</span>
    <span>9 online</span><span>2 in public sessions</span></article>
    <article><span>MS-074</span><span>4D53004A</span>
    <span>3 online</span><span>2 in game</span></article>
    <article><span>Bad</span><span>zzzzzzzz</span><span>1 online</span></article>
    </section>)");
  assert(rows.size() == 3 && rows[0].id == 0x4D530064 && rows[0].title == "Halo 2");
  assert(rows[0].detail == "9 online / 2 in public sessions");
  assert(rows[1].detail == "3 online / 2 in game");
  assert(!rows[2].id && rows[2].title == "A & B" && rows[2].detail == "2026-12-31 03:00 UTC");
  try
  {
    ParseActivity("<html>offline</html>");
    assert(false);
  }
  catch (const std::runtime_error&) {}
  if (argc == 2)
  {
    std::ifstream file(argv[1]);
    const std::string page((std::istreambuf_iterator<char>(file)), {});
    for (const auto& row : ParseActivity(page))
      std::cout << row.title << " : " << row.detail << '\n';
  }
}
