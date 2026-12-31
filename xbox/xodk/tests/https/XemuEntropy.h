// SPDX-License-Identifier: MIT
// xemu-only entropy source. See xbox/xodk/tests/https/README.md.
// Require explicit -cpu pentium3,+rdrand and a non-deterministic xemu run.
#include <cpuid.h>
#include <cstring>
#include <mbedtls/entropy.h>
#include <mbedtls/platform_util.h>

namespace
{
__attribute__((target("rdrnd"), noinline))
bool ReadHostWord(unsigned int* word)
{
  return __builtin_ia32_rdrand32_step(word) != 0;
}

int CollectXemuEntropy(void*, unsigned char* output, size_t capacity, size_t* produced)
{
  *produced = 0;
  unsigned int a, b, c, d;
  if (!__get_cpuid(1, &a, &b, &c, &d) || !(c & bit_RDRND) || capacity < 32)
    return MBEDTLS_ERR_ENTROPY_SOURCE_FAILED;

  unsigned int words[8]{};
  for (auto& word : words)
  {
    if (!ReadHostWord(&word))
    {
      mbedtls_platform_zeroize(words, sizeof(words));
      return MBEDTLS_ERR_ENTROPY_SOURCE_FAILED;
    }
  }
  std::memcpy(output, words, sizeof(words));
  *produced = sizeof(words);
  mbedtls_platform_zeroize(words, sizeof(words));
  return 0;
}
} // namespace
