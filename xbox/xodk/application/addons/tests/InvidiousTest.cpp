// SPDX-License-Identifier: GPL-2.0-or-later
#include "../InvidiousApi.h"
#include <algorithm>
#include <cassert>
#include <chrono>
#include <fstream>
#include <iostream>

using namespace KODI::Xbox::Invidious;
std::string Read(const char* path)
{
  std::ifstream file(path);
  return {std::istreambuf_iterator<char>(file), {}};
}

int main(int argc, char** argv)
{
  const std::string origin = "http://10.0.2.2:48975";
  assert(Videos(R"([{},null,{"videoId":"../bad","title":"invalid"}])").empty());
  auto rows = Videos(R"([{"videoId":"Xbox_000001","title":"[x]","nested":{"title":"other"}}])");
  assert(rows.size() == 1 && rows[0].title == " x ");
  assert(Stream("{}", origin).empty());
  assert(Stream(R"({"nested":{"formatStreams":[]}})", origin).empty());
  assert(Stream("not json", origin).empty());
  auto sample = [&](std::string url, std::string resolution = "360p") {
    nlohmann::json row = {{"type","video/mp4"},{"resolution",resolution},{"url",url}};
    return Stream(nlohmann::json{{"formatStreams",{row}}}.dump(), origin);
  };
  assert(sample(origin + "/videoplayback?a=1") == "/videoplayback?a=1");
  assert(sample("/videoplayback?a=1", "240p") == "/videoplayback?a=1");
  assert(sample("/videoplayback?a=1", "720p").empty());
  assert(sample(origin + ".bad/videoplayback?a=1").empty());
  assert(sample("/videoplayback?a=\r\nx").empty());
  assert(sample("/admin?x=1").empty());
  if (argc != 3)
    return 0;
  auto list = Read(argv[1]), info = Read(argv[2]);
  std::vector<double> times;
  for (int trial = 0; trial < 11; ++trial)
  {
    auto before = std::chrono::steady_clock::now();
    for (int i = 0; i < 1000; ++i)
    {
      auto videos = Videos(list);
      auto url = Stream(info, origin);
      if (videos.size() != 20 || url != "/videoplayback?height=360")
        return 1;
    }
    times.push_back(std::chrono::duration<double, std::micro>(
        std::chrono::steady_clock::now() - before).count() / 1000);
  }
  std::sort(times.begin(), times.end());
  std::cout << "Native median us " << times[5] << '\n';
}
