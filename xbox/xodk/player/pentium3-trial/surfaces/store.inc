// SPDX-License-Identifier: GPL-2.0-or-later
        // H.264 luma and chroma sized updates, aligned within the allocation.
        // Only the caller of StoreTexels can guarantee non-overlapping source.
        const size_t bytes = static_cast<size_t>(region.width) * texelBytes;
        if (texelBytes == 1 && region.x == 0 && storage.pitch == bytes &&
            (bytes == 1280 || bytes == 640) && region.height >= 128 &&
            !(reinterpret_cast<uintptr_t>(level) & 63) &&
            !(reinterpret_cast<uintptr_t>(view.texels) & 15) && !(view.rowBytes & 15)) {
            for (GLsizei row=0; row<region.height; ++row) {
                auto* to = level + static_cast<size_t>(region.y + row) * storage.pitch;
                auto* from = view.texels + static_cast<size_t>(row) * view.rowBytes;
                for (size_t i=0; i<bytes; i+=64) {
                    if (i+256 < bytes) __builtin_prefetch(from+i+256,0,0);
                    asm volatile(
                       "movaps 0(%0), %%xmm0\n\t"
                       "movaps 16(%0), %%xmm1\n\t"
                       "movaps 32(%0), %%xmm2\n\t"
                       "movaps 48(%0), %%xmm3\n\t"
                       "movntps %%xmm0, 0(%1)\n\t"
                       "movntps %%xmm1, 16(%1)\n\t"
                       "movntps %%xmm2, 32(%1)\n\t"
                       "movntps %%xmm3, 48(%1)\n\t"
                       :: "r"(from+i), "r"(to+i):"xmm0","xmm1","xmm2","xmm3","memory");
                }
            }
            asm volatile("sfence":::"memory");
            return;
        }
