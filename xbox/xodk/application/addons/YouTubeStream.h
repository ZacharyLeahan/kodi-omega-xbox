// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <memory>
#include <string>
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
void Browse();
std::shared_ptr<Stream> Acquire(const std::string& path);
}
