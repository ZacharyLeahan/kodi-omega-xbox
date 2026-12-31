// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "utils/StringUtils.h"
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
#include <charconv>
#include <chrono>
#include <stdexcept>

namespace KODI::Xbox::LanHttp
{
template<class Server>
bool Endpoint(std::string value, Server& server)
{
  StringUtils::Trim(value);
  if (value.starts_with("http://"))
    value.erase(0, 7);
  if (value.ends_with('/'))
    value.pop_back();
  if (value.size() > 21 || value.find_first_not_of("0123456789.:") != value.npos)
    return false;
  const auto split = value.find(':');
  if (split != value.npos)
  {
    const auto end = value.data() + value.size();
    auto rc = std::from_chars(value.data() + split + 1, end, server.port);
    if (rc.ec != std::errc{} || rc.ptr != end || server.port < 1 || server.port > 65535)
      return false;
    value.resize(split);
  }
  in_addr ip{};
  if (inet_pton(AF_INET, value.c_str(), &ip) != 1)
    return false;
  const auto host = ntohl(ip.s_addr);
  if ((host >> 24) != 10 && (host >> 20) != 0xac1 && (host >> 16) != 0xc0a8 &&
      (host >> 22) != 0x191)
    return false;
  server.host = value;
  return true;
}

struct Socket
{
  int fd{socket(AF_INET, SOCK_STREAM, 0)};
  ~Socket() { if (fd >= 0) close(fd); }
};

// Direct HTTP on an explicitly selected private network. Never follow redirects
// with a user credential. HTTP/1.0 keeps the bounded JSON responses unchunked.
template<class Server>
std::string Receive(const Server& server, const std::string& path, const std::string& body,
                    bool image, const std::string& service)
{
  Socket stream;
  sockaddr_in address{};
  address.sin_family = AF_INET;
  address.sin_port = htons(server.port);
  if (stream.fd < 0 || inet_pton(AF_INET, server.host.c_str(), &address.sin_addr) != 1)
    throw std::runtime_error("Invalid network address.");
  int timeout = image ? 1500 : 6000;
  setsockopt(stream.fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
  setsockopt(stream.fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout));
  if (connect(stream.fd, reinterpret_cast<sockaddr*>(&address), sizeof(address)) != 0)
    throw std::runtime_error("Cannot reach " + service + ". Check the server address and port.");
  auto query = std::string(body.empty() ? "GET " : "POST ") + path + " HTTP/1.0\r\nHost: " +
      server.Address() + "\r\n" + server.Header() +
      "Connection: close\r\nAccept: " + (image ? "image/jpeg" : "application/json") +
      "\r\nAccept-Encoding: identity\r\n";
  if (!body.empty())
    query += "Content-Type: application/json\r\nContent-Length: " + std::to_string(body.size()) + "\r\n";
  query += "\r\n" + body;
  for (size_t sent = 0; sent < query.size();)
  {
    const auto count = send(stream.fd, query.data() + sent, query.size() - sent, 0);
    if (count <= 0)
      throw std::runtime_error(service + " request failed.");
    sent += count;
  }
  std::string data;
  char block[2048];
  const auto until = std::chrono::steady_clock::now() + std::chrono::seconds(image ? 2 : 15);
  for (;;)
  {
    const auto count = recv(stream.fd, block, sizeof(block), 0);
    if (count < 0 || std::chrono::steady_clock::now() > until)
      throw std::runtime_error(service + " stopped responding.");
    if (count == 0)
      break;
    if (data.size() + count > (image ? 68 : 160) * 1024)
      throw std::runtime_error(service + " response too large. Try a narrower search.");
    data.append(block, count);
  }
  const size_t end = data.find("\r\n\r\n");
  if (end == data.npos || end < 12 || !data.starts_with("HTTP/1."))
    throw std::runtime_error(service + " did not return an HTTP response.");
  const auto code = data.substr(9, 3);
  if (code == "204")
    return {};
  if (service == "Jellyfin" && (code == "401" || code == "403"))
    throw std::runtime_error("Access denied. Check Quick Connect and sign in again.");
  if (code != "200")
    throw std::runtime_error(service + " request failed. Check your server settings.");
  data.erase(0, end + 4);
  return data;
}
} // namespace KODI::Xbox::LanHttp
