// SPDX-License-Identifier: MIT
// Host mocks for the real audio paths extracted by check.py. No SDK runtime or hardware.
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>

#include "counters.h"
#include "counters.inc"
#include "stream.h"
#include "stream.inc"

using Uint8 = uint8_t;
using Uint64 = uint64_t;
struct SDL_AudioSpec
{
    int format = 2, channels = 2, freq = 48000;
};
constexpr int SDL_AUDIO_F32 = 4, SDL_AUDIO_UNKNOWN = 0;
constexpr int RING_CHUNKS = 4, MOST_CHUNKS_AHEAD = 2, MIX_SPAN = 1;
constexpr Uint64 STALL_LIMIT_MS = 200, POLL_INTERVAL_MS = 2;
#define SDL_min std::min
#define SDL_AUDIO_FRAMESIZE(s) ((s).channels * (s).format)
#define SDL_AUDIO_BYTESIZE(f) (f)
#define SDL_assert assert
#define SDL_memset memset
#define SDL_memcpy memcpy
#define SDL_copyp(out, in) (*(out) = *(in))
struct Layout
{
    int groupCount = 1;
    struct Group
    {
        int channels = 2;
    } groups[1];
} layout;
struct PrivateAudioData
{
    void *ringMemory[1]{};
    unsigned chunkBytes[1] = {4096}, voices[1] = {};
    int chunkFrames = 1024, sampleRate = 48000, nextChunk = 1, bytesPerSample = 2;
    bool mixSpanOpen = false, dropBuffer = false;
    int underruns = 0, dropped = 0;
    Layout *layout = &::layout;
};
struct SDL_AudioStream
{
    SDL_AudioSpec src_spec, dst_spec;
    int *dst_chmap = nullptr;
    SDL_AudioStream *next_binding = nullptr;
    int result = 0;
};
using SDL_AudioPostmixCallback = void (*)(void *, SDL_AudioSpec *, float *, int);
struct SDL_LogicalAudioDevice
{
    SDL_AudioStream *bound_streams = nullptr;
    SDL_LogicalAudioDevice *next = nullptr;
    int paused = 0;
    float gain = 1;
    SDL_AudioPostmixCallback postmix = nullptr;
    void *postmix_userdata = nullptr;
};
struct SDL_AudioDevice
{
    PrivateAudioData hidden;
    SDL_AudioSpec spec;
    SDL_LogicalAudioDevice *logical_devices = nullptr;
    bool recording = false, simple_copy = true;
    int shutdown = 0, zombie = 0, buffer_size = 4096, work_buffer_size = 8192, lock = 0;
    int *chmap = nullptr, silence_value = 0;
    Uint8 physical[4096]{}, work_buffer[8192]{};
    float mixer[2048]{}, postmix_buffer[2048]{}; void* mix_buffer = mixer;
    Uint8 *GetDeviceBuf(SDL_AudioDevice *, int *)
    {
        return physical;
    }
    bool PlayDevice(SDL_AudioDevice *, const Uint8 *, int)
    {
        return true;
    }
};
PrivateAudioData &DataOf(SDL_AudioDevice *d)
{
    return d->hidden;
}
unsigned KeTickCount = 1, playCursor = 0, disconnected = 0;
namespace apu
{
unsigned GetPlaybackOffset(unsigned)
{
    return playCursor;
}
} // namespace apu
namespace xodk::profile
{
int lead = 0;
void SetAudioStreamBufferedMilliseconds(int ms)
{
    lead = ms;
}
void EndScope(int)
{
}
} // namespace xodk::profile
void CopyGroup(...)
{
    assert(false);
}
Uint64 SDL_GetTicks()
{
    return KeTickCount;
}
void SDL_Delay(int ms)
{
    KeTickCount += ms;
}
int SDL_GetAtomicInt(int *v)
{
    return *v;
}
void SDL_LockMutex(int)
{
}
void SDL_UnlockMutex(int)
{
}
void SetAudioDeviceZombieFunctions(SDL_AudioDevice *)
{
    assert(false);
}
bool AudioDeviceCanUseSimpleCopy(SDL_AudioDevice *d)
{
    return d->simple_copy;
}
bool SDL_AudioSpecsEqual(...)
{
    return true;
}
bool SDL_AudioChannelMapsEqual(...)
{
    return true;
}
void ConvertAudio(...)
{
}
void MixFloat32Audio(...)
{
}
void SDL_AudioDeviceDisconnected(SDL_AudioDevice *)
{
    ++disconnected;
}
int SDL_GetAudioStreamDataAdjustGain(SDL_AudioStream *s, Uint8 *out, int n, float)
{
    assert(s->result <= n);
    if (s->result > 0)
        memset(out, 0x5a, s->result);
    return s->result;
}
#include "playback.inc"

void test_driver()
{
    SDL_AudioDevice d;
    auto &data = d.hidden;
    Uint8 ring[16384], block[4096];
    data.ringMemory[0] = ring;
    memset(block, 0xaa, sizeof(block));
    memset(ring, 0, sizeof(ring));
    assert(omega_audio_buffered_ms() == -1 && !omega_audio_hz());
    omega_sdl_stats::opened(data.sampleRate, data.chunkFrames);
    assert(omega_audio_hz() == 48000 && omega_audio_chunk_frames() == 1024);
    assert(WaitDevice(&d) && omega_audio_buffered_ms() == 21);
    assert(PlayDevice(&d, block, sizeof(block)) && !memcmp(ring + 4096, block, sizeof(block)));
    assert(omega_audio_buffers() == 1 && omega_audio_frames() == 1024);
    assert(omega_audio_buffered_ms() == 42 && omega_audio_buffered_frames() == 2048);
    assert(omega_audio_lead_tick_ms() == 1 && xodk::profile::lead == 42);
    playCursor = 2048 + 100; // cursor reached the next unwritten chunk
    assert(WaitDevice(&d) && data.nextChunk == 3);
    assert(omega_underruns() == 1 && data.underruns == 1 && omega_audio_buffered_frames() == 924);
    for (Uint8 b : ring)
        assert(!b);
    playCursor = 0; // freeze three chunks behind, hold until the drop threshold
    assert(WaitDevice(&d) && data.dropBuffer && KeTickCount == 203);
    assert(PlayDevice(&d, block, sizeof(block)));
    assert(omega_audio_drops() == 1 && data.dropped == 1 && omega_audio_buffers() == 1);
    playCursor = 1024;
    assert(WaitDevice(&d) && !data.dropBuffer && PlayDevice(&d, block, 2048));
    assert(omega_audio_buffers() == 2 && omega_audio_frames() == 1536);
    assert(omega_audio_buffered_ms() == 64 && omega_audio_lead_tick_ms() == 203);
    omega_sdl_stats::closed();
    assert(omega_audio_buffered_ms() == -1 && omega_audio_last_buffered_ms() == 64);
    omega_sdl_stats::opened(44100, 512);
    assert(omega_audio_opens() == 2 && omega_audio_hz() == 44100);
    assert(omega_underruns() == 1 && omega_audio_drops() == 1);
    omega_sdl_stats::closed();
    puts("PASS driver ring fill, underrun, stall drop, short write, close and reopen");
}
void test_mixer()
{
    SDL_AudioDevice d;
    SDL_AudioStream video, menu;
    SDL_LogicalAudioDevice logical;
    d.logical_devices = &logical;
    logical.bound_streams = &video;
    omega_audio_watch(&video);
    logical.paused = 1;
    assert(SDL_PlaybackAudioThreadIterate(&d) && !omega_audio_requested_frames());
    logical.paused = 0;
    video.result = 4096;
    assert(SDL_PlaybackAudioThreadIterate(&d) && omega_audio_requested_frames() == 1024);
    video.result = 2048;
    assert(SDL_PlaybackAudioThreadIterate(&d));
    assert(omega_audio_short_reads() == 1 && omega_audio_missing_frames() == 512);
    assert(d.physical[2047] == 0x5a && !d.physical[2048]);
    d.simple_copy = false;
    video.next_binding = &menu; // silent second stream does not count
    video.result = 4096;        // float stereo requests 8192 bytes
    assert(SDL_PlaybackAudioThreadIterate(&d));
    assert(omega_audio_short_reads() == 2 && omega_audio_missing_frames() == 1024);
    video.result = 0;
    assert(SDL_PlaybackAudioThreadIterate(&d));
    assert(omega_audio_short_reads() == 3 && omega_audio_missing_frames() == 2048);
    video.result = -1;
    assert(SDL_PlaybackAudioThreadIterate(&d) && disconnected == 1);
    assert(omega_audio_read_errors() == 1 && omega_audio_missing_frames() == 2048);
    omega_audio_watch(nullptr);
    video.result = 0;
    assert(SDL_PlaybackAudioThreadIterate(&d));
    assert(omega_audio_requested_frames() == 5120 && omega_audio_stream_rate() == 48000);
    puts("PASS selected active mixer stream, pause, short and empty reads, silence fill, error and deselection");
}
int main()
{
    test_driver();
    test_mixer();
}
