// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <algorithm>
#include <cstdint>
#include <iterator>

namespace KODI::Xbox::Insignia
{
struct Game
{
  uint32_t id;
  const char* name;
  bool matchmaking;
};

inline constexpr Game games[] = {
#include "InsigniaGames.inc"
};

inline const Game* Find(uint32_t id)
{
  const auto it = std::lower_bound(std::begin(games), std::end(games), id,
                                   [](const Game& game, uint32_t value) { return game.id < value; });
  return it != std::end(games) && it->id == id ? it : nullptr;
}

inline const char* Features(const Game& game)
{
  return game.matchmaking ? "Insignia / Insignia matchmaking" : "Insignia";
}
} // namespace KODI::Xbox::Insignia
