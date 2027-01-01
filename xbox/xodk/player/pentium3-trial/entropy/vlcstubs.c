/* SPDX-License-Identifier: LGPL-2.1-or-later
 * The VLC test uses FFmpeg's real static table initialization. Any attempted
 * heap allocation by the static VLC tables is a test failure.
 */
#include <stddef.h>
void av_log(void* ctx, int level, const char* msg, ...) {}
void avpriv_request_sample(void* ctx, const char* msg, ...) { __builtin_trap(); }
void av_free(void* p)
{
  if (p)
    __builtin_trap();
}
void av_freep(void* p) { __builtin_trap(); }
void* av_malloc_array(size_t n, size_t s) { __builtin_trap(); }
void* av_mallocz(size_t n) { __builtin_trap(); }
void* av_realloc_f(void* p, size_t nelem, size_t size) { __builtin_trap(); }
void abort(void) { __builtin_trap(); }
