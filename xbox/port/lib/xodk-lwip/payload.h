// SPDX-License-Identifier: BSD-3-Clause
// Optional LWIP_CHKSUM for XODK's 32-bit little-endian x86 target.
// All dispatchers, chain ordering, odd boundaries, protocol trailers and
// exported functions remain the supplied lwIP inet_chksum.c implementation.
#pragma once
#include <stdint.h>
#if !defined(__i386__) || !defined(__SSE__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "This trial requires SSE1-capable little-endian i386."
#endif

// Preserve the original spelling and implementation for ABI and small calls.
#define LWIP_CHKSUM_ALGORITHM 2
extern uint16_t lwip_standard_chksum(const void*, int);

static inline uint32_t omega_rx_add_line(uint32_t sum, const unsigned char* p)
{
    // End-around carry in base 2^32 also folds correctly in base 2^16.
    // After plain ADD, followed by ADC, the largest 33-bit intermediate
    // is 0x1fffffffe. End-around ADC $0 therefore cannot overflow again.
    __asm__(
        "addl    0(%1), %0\n\t"
        "adcl    4(%1), %0\n\t"
        "adcl    8(%1), %0\n\t"
        "adcl   12(%1), %0\n\t"
        "adcl   16(%1), %0\n\t"
        "adcl   20(%1), %0\n\t"
        "adcl   24(%1), %0\n\t"
        "adcl   28(%1), %0\n\t"
        "adcl   $0, %0"
        : "+&r"(sum)
        : "r"(p), "m"(*(const unsigned char (*)[32])p)
        : "cc");
    return sum;
}

__attribute__((noinline))
static uint16_t omega_rx_payload(const unsigned char* p, unsigned n)
{
    // Caller passes an even address, at least 128 readable bytes. A normal
    // Ethernet/IPv4 TCP header starts 14+20 bytes from an aligned RX slot.
    uint32_t sum = 0;
    if ((uintptr_t)p & 2) {
        sum = (unsigned)p[0] | ((unsigned)p[1] << 8);
        n -= 2;
        p += 2;
    }
#ifndef OMEGA_RX_NO_HINT
    // T0 lets the normal socket copy benefit from these lines too. No SIMD
    // registers, writes, extra reference or hint outside the pbuf fragment.
    while (n > 128) {
        __builtin_prefetch(p + 128, 0, 3);
        sum = omega_rx_add_line(sum, p);
        p += 32;
        n -= 32;
    }
#endif
    while (n >= 32) {
        sum = omega_rx_add_line(sum, p);
        p += 32;
        n -= 32;
    }
    sum = (sum >> 16) + (sum & 65535u);
    while (n >= 2) {
        sum += (unsigned)p[0] | ((unsigned)p[1] << 8);
        p += 2;
        n -= 2;
    }
    if (n) sum += *p;
    sum = (sum >> 16) + (sum & 65535u);
    sum = (sum >> 16) + (sum & 65535u);
    return (uint16_t)sum;
}

static inline uint16_t omega_rx_checksum(const void* p, int n)
{
    if (n < 128 || ((uintptr_t)p & 1u))
        return lwip_standard_chksum(p, n);
    return omega_rx_payload((const unsigned char*)p, (unsigned)n);
}

#define LWIP_CHKSUM omega_rx_checksum
