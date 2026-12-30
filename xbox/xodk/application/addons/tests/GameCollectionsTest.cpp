// SPDX-License-Identifier: GPL-2.0-or-later
#include "../../../../port/xbmc/platform/xbox/filesystem/GameCollections.h"

#include <cassert>

int main()
{
  using namespace GameCollections;
  for (const auto* label : {"Players 1-4", "Players: 1 - 2", "2 Players", "Local multiplayer",
                            "Local co-op", "SPLIT-SCREEN", "Local players 2-4"})
    assert(CouchLabel(label));
  for (const auto* label : {"Players 1", "System Link", "Online players 1-4", "Xbox Live",
                            "4", "Players 16", "Players 1-16", "Players 4-2", "Unknown",
                            "Multiplayer", "Insignia matchmaking", "System Link 2 players"})
    assert(!CouchLabel(label));
  assert(CouchLabel("1-4", true) && CouchLabel("2", true));
  assert(!CouchLabel("1", true) && !CouchLabel("", true));
  WallFilters filters{};
  assert(filters.collection == All && filters.titleIds.empty());
}
