// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <atomic>
#include <memory>
#include <string>
#include <vector>
#include <cstdint>
struct AVPacket;
namespace KODI::Xbox::YouTube
{
class Stream
{
public:
  virtual ~Stream() = default;
  virtual const std::string& Header() const = 0;
  virtual double Duration() const = 0;
  virtual double Fps() const = 0;
  virtual int Read(AVPacket*) = 0;
  virtual bool Seek(int64_t milliseconds) = 0;
  virtual void Presented(int64_t milliseconds) = 0;
  size_t position{};
};
struct SearchResult
{
  std::string id, title, channel, duration;
};
struct Prepared
{
  std::string id, title;
  std::shared_ptr<Stream> stream;
};
std::vector<SearchResult> FindVideos(const std::string& query);
Prepared Prepare(const std::string& id, const std::atomic<bool>* cancelled = nullptr);
bool Start(Prepared video);
std::string CurrentId(const std::string& path);
void Browse();
std::shared_ptr<Stream> Acquire(const std::string& path);
}
