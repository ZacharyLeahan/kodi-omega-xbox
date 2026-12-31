// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <string>

namespace KODI::Xbox::Invidious
{
bool Resolve(const std::string& key, std::string& host, int& port, std::string& target);
}
