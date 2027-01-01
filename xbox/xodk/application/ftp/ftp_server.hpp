// SPDX-License-Identifier: MIT
#pragma once
#include <string>

namespace kodi::ftp {
struct Status
{
    bool listening{};
    int connections{};
    int uploads{};
    int downloads{};
};
Status GetStatus();

inline std::string HomeLabel(const Status& value)
{
    if (!value.connections)
        return {};
    std::string text = "FTP " + std::to_string(value.connections);
    if (value.uploads)
        text += " ↑";
    if (value.downloads)
        text += " ↓";
    return text;
}

void Start(const std::string& user, const std::string& pass);
void Stop(bool wait);
std::string GetListeningAddress();
}
