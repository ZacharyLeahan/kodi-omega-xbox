// SPDX-License-Identifier: MIT
// Companion to the borrowed-plane binder. Based on XODK texture/images.cpp,
// texture/back_buffer_texture.cpp and state/resources.cpp (XODK contributors).
// Call only on the render thread under the player frame lock. No waiting,
// GPU allocations, unbinding, or changes to currently sampled textures.
#include "engines/opengl/texture/textures.h"
#include "engines/opengl/emit/emitter.h"
#include "engines/opengl/framebuffer/framebuffers.h"
#include "engines/opengl/state/resources.h"
#include <xodk/graphics/gpu.hpp>
#include <cstddef>

extern "C" bool XboxRetireVideoPlanes(const GLuint* names, const uint8_t* allocation,
                                      std::size_t bytes, uint32_t fence)
{
    using namespace xodk::graphics::gl;
    namespace gpu = xodk::graphics::gpu;
    auto* ctx = CurrentContext();
    if (!ctx || ctx->error != GL_NO_ERROR || !names || !allocation || !bytes ||
        !fence || !gpu::IsAcquired() || !gpu::HasPassed(fence))
        return false;

    // Verify the entire set without mutating any object. A different last
    // fence or pending draw means our record cannot prove exclusive access.
    TextureObject* old[3]{};
    const uintptr_t base = reinterpret_cast<uintptr_t>(allocation);
    std::size_t end = 0;
    for (int i=0; i<3; ++i) {
        if (!names[i]) return false;
        const auto it = ctx->objects.textures.find(names[i]);
        if (it == ctx->objects.textures.end() || !it->second) return false;
        auto& t = *it->second;
        const auto& s = t.storage;
        const auto& level = t.levels[0][0];
        if (t.name != names[i] || t.target != GL_TEXTURE_2D || t.drawnInto ||
            t.use.pending || t.use.fence != fence || t.palette.memory || t.paletteUse.pending ||
            !s.borrowed || !s.memory || s.format != Storage::L8 || s.swizzled ||
            s.levelCount != 1 || s.depth != 1 || s.faces != 1 ||
            !s.bytes || s.bytes != s.faceBytes || !s.height || s.height > 720 ||
            !s.width || s.width > 1280 || s.pitch < s.width || s.pitch > 2048 ||
            (s.pitch & 63) || s.bytes != std::size_t(s.pitch)*s.height ||
            !level.defined || level.storage != Storage::L8 || level.compressed ||
            level.width != int(s.width) || level.height != int(s.height))
            return false;
        const uintptr_t addr = reinterpret_cast<uintptr_t>(s.memory);
        if ((addr & 127) || addr < base || addr-base < end ||
            addr-base > bytes || s.bytes > bytes-(addr-base))
            return false;
        end = (addr-base) + s.bytes;
        for (const auto& unit : ctx->state.texture.units)
            for (const auto* bound : unit.bound)
                if (bound == &t) return false;
        for (const auto* stage : ctx->objects.stageTextures)
            if (stage == &t) return false;
        for (const auto* use : ctx->objects.pendingUses)
            if (use == &t.use || use == &t.paletteUse) return false;
        for (const auto* back : ctx->objects.backBufferTextures)
            if (back == &t) return false;
        if (ctx->framebuffers) {
            for (const auto& item : ctx->framebuffers->framebuffers)
                if (item.second)
                    for (const auto& a : item.second->attachments)
                        if (a.texture == &t) return false;
            const auto* bound = ctx->framebuffers->bound;
            if (bound)
                for (const auto& a : bound->attachments)
                    if (a.texture == &t) return false;
        }
        old[i] = &t;
    }
    // The SDK's borrowed branch clears storage without freeing decoder RAM.
    // Forget the only defined level and both memos that held its address.
    // The texture objects, names, parameters and three-set rotation survive.
    for (auto* t : old) {
        FreeTexture(*ctx, *t);
        t->levels[0][0] = TextureLevel{};
        t->use = GpuUse{};
        t->completeness = TextureObject::CompletenessMemo{};
        t->stage = TextureObject::StageMemo{};
        TextureStorageChanged(*ctx, *t);
    }
    MarkTexturesDirty(*ctx);
    return true;
}
