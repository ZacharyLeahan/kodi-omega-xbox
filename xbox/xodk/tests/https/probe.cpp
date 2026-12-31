// SPDX-License-Identifier: MIT
#include <xodk/debug/screen.hpp>
#include <xodk/graphics/video.hpp>
#include <xodk/network/network.hpp>
#include <xodk/network/tls.hpp>
#include <array>
#include <chrono>
#include <thread>

namespace net = xodk::network;
namespace tls = net::tls;
using xodk::debug::screen::Print;

int main()
{
  if (!xodk::graphics::video::SetMode(640, 480, 32, 0))
    return 1;
  Print("OMEGA  /  HTTPS CHECK\n\n");
#ifdef OMEGA_TEST_RDRAND
  Print("xemu build  /  requires -cpu pentium3,+rdrand\n");
#else
  Print("Stock XODK build  /  timing jitter\n");
#endif
  tls::SetRandomSeedFile(nullptr); // Independent of saved state. Never print random bytes.
  const auto init = net::Initialize(nullptr);
  Print("Network             %s\n", net::DescribeInitializeResult(init));
  std::array<std::byte, 32> bytes{};
  const auto first = tls::GenerateRandom(bytes);
  const auto second = tls::GenerateRandom(bytes);
  const auto info = tls::GetRandomInfo();
  Print("First RNG call      %s\nSecond RNG call     %s\n", tls::DescribeResult(first),
        tls::DescribeResult(second));
  Print("Seeded              %s (%u ms)\nSaved seed read     %s\n",
        info.seeded ? "yes" : "no", info.seedingMilliseconds, info.seedFileRead ? "yes" : "no");
  tls::CertificateAuthorities ca;
  auto result = tls::LoadCertificateAuthorities(ca, tls::DISC_CA_BUNDLE_PATH);
  Print("CA bundle           %s\n", tls::DescribeResult(result));
  tls::ClientSettings settings;
  settings.authorities = &ca;
  settings.validityDates = tls::ValidityDates::ALWAYS_CHECK;
  tls::HttpResponse response{};
  if (result == tls::Result::SUCCESS)
  {
    Print("\nGET https://www.youtube.com/robots.txt\n");
    result = tls::HttpsGet("https://www.youtube.com/robots.txt", settings, &response, 128 * 1024);
    Print("Verified HTTPS      %s\nHTTP status         %d (%u bytes)\n",
          tls::DescribeResult(result), response.status, unsigned(response.body.size()));
  }
  const bool pass = init == net::InitializeResult::SUCCESS && first == tls::Result::SUCCESS &&
                    second == tls::Result::SUCCESS && info.seeded && !info.seedFileRead &&
                    result == tls::Result::SUCCESS && response.status == 200 && !response.body.empty();
  Print("\n%s\n", pass ? "PASS" : "FAIL");
  for (;;)
    std::this_thread::sleep_for(std::chrono::seconds(1));
}
