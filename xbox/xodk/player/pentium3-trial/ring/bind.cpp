// SPDX-License-Identifier: MIT
// SPDX-FileCopyrightText: 2026 XODK contributors
// Based on XODK texture/back_buffer_texture.cpp and Omega's yt-gpu binder.
// Private SDK adapter, must be rebuilt against the exact GL library in use.
#include "engines/opengl/texture/textures.h"
#include "engines/opengl/emit/emitter.h"
#include "engines/opengl/framebuffer/framebuffers.h"
#include "engines/opengl/state/resources.h"
#include <xodk/runtime/memory.hpp>
#include <xodk/graphics/gpu.hpp>

extern "C" uint32_t XboxVideoFence()
{
    using namespace xodk::graphics::gl;
    auto* ctx = CurrentContext();
    return ctx ? FenceUses(*ctx) : 0;
}

extern "C" bool XboxBindVideoPlanes(const GLuint* names, const uint8_t* const* data,
                                    const int* pitch, int width, int height)
{
    using namespace xodk::graphics::gl;
    using namespace xodk::runtime::memory;
    auto* ctx = CurrentContext();
    if (!ctx || width < 1 || width > 1280 || height < 1 || height > 720 ||
        pitch[0] < width || pitch[0] > 2048 || pitch[1] != pitch[0]/2 ||
        pitch[1] != pitch[2] || (pitch[0] & 127))
        return false;

    TextureObject* planes[3]{};
    TextureStorage storage[3]{};
    for (int i=0; i<3; ++i) {
        if (!data[i] || !names[i]) return false;
        const auto it = ctx->objects.textures.find(names[i]);
        if (it == ctx->objects.textures.end() || !it->second) return false;
        auto& t = *it->second;
        if (t.name != names[i] || t.target != GL_TEXTURE_2D ||
            (t.storage.memory && !t.storage.borrowed) || IsInUse(*ctx, t.use))
            return false;
        planes[i] = &t;
        for (int j=0; j<i; ++j) if (planes[i]==planes[j]) return false;
        auto& s = storage[i];
        s.memory = const_cast<uint8_t*>(data[i]);
        s.borrowed = true;
        s.format = Storage::L8;
        s.swizzled = false;
        s.width = i ? (width+1)/2 : width;
        s.height = i ? (height+1)/2 : height;
        s.depth = s.levelCount = 1;
        s.pitch = pitch[i];
        s.bytes = s.faceBytes = size_t(s.pitch)*s.height;
        const auto addr = GetPhysicalAddress(data[i]);
        if (!addr || (addr & 127) || addr > GPU_ADDRESS_LIMIT ||
            s.bytes-1 > GPU_ADDRESS_LIMIT-addr)
            return false;
    }

    // Decode surfaces are cached. A store fence alone cannot flush dirty PIII cache lines.
    __asm__ __volatile__("sfence\n\twbinvd" ::: "memory");
    for (int i=0; i<3; ++i) {
        auto& t = *planes[i];
        t.storage = storage[i];
        t.levels[0][0] = TextureLevel{true,int(storage[i].width),int(storage[i].height),1,0,
                                     GL_LUMINANCE8,BaseFormat::LUMINANCE,Storage::L8,false};
        TextureStorageChanged(*ctx,t);
    }
    TextureImagesChanged();
    MarkTexturesDirty(*ctx);
    return true;
}
