# SPDX-License-Identifier: MIT
"""Generate an instrumented XODK SDL unit in memory. No SDK source edits."""
from pathlib import Path
import hashlib


HERE = Path(__file__).resolve().parent
DRIVER = Path("src/engines/sdl3/audio/sdl_audio.cpp")
SOURCE_SHA256 = "da0f94a50657aee4f855676f3018d27ff6dbaa63fac39bc8cde7bdec0df93c03"


def generate(sdk):
    original = (sdk / DRIVER).read_text(encoding="utf-8")
    if hashlib.sha256(original.encode()).hexdigest() != SOURCE_SHA256:
        raise SystemExit("Unexpected SDL driver. Use the v0.1.16-BETA XODK source tree.")
    text = original

    def replace(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise SystemExit("Unexpected driver layout around " + repr(old[:50]))
        text = text.replace(old, new, 1)

    prefix = "namespace {\n\nnamespace apu = xodk::audio::apu;"
    replace(prefix, (HERE / "counters.inc").read_text(encoding="utf-8") + "\n" + prefix)
    profile = "    xodk::profile::SetAudioStreamBufferedMilliseconds"
    replace(profile + "(milliseconds);", profile + "(milliseconds);\n"
            "    omega_sdl_stats::queued(static_cast<unsigned>(frames), milliseconds, KeTickCount);")
    replace(profile + "(0);", profile + "(0);\n"
            "    omega_sdl_stats::opened(data->sampleRate, data->chunkFrames);")
    replace(profile + "(-1);", profile + "(-1);\n    omega_sdl_stats::closed();")
    replace('    xodk::profile::Mark("audio stream dry", data.underruns);\n'
            '    DbgPrint("SDL audio: underrun %d\\n", data.underruns);',
            "    omega_sdl_stats::dry();")
    replace('            DbgPrint("SDL audio: the voice stands still, buffer %d dropped\\n", data.dropped);',
            "            omega_sdl_stats::drop();")
    advance = "    data.nextChunk = (data.nextChunk + 1) % RING_CHUNKS;"
    replace(advance, advance + "\n    omega_sdl_stats::wrote(static_cast<unsigned>(frameCount));")
    return original, text


SDL_UNIT = Path("src/audio/SDL_audio.c")
SDL_SHA256 = "a6b460f21e19410fc46f12879df64c8f5a78b481741ec59a9e84b4f8d2c0d7dd"


def generate_stream(sdl):
    original = (sdl / SDL_UNIT).read_text(encoding="utf-8")
    if hashlib.sha256(original.encode()).hexdigest() != SDL_SHA256:
        raise SystemExit("Unexpected SDL source. Use pinned SDL f00dc919ca35b9756316e86c4777392de442f9b2")
    before = "bool SDL_PlaybackAudioThreadIterate(SDL_AudioDevice *device)"
    simple = "            const int br = SDL_GetAtomicInt(&logdev->paused) ? 0 : SDL_GetAudioStreamDataAdjustGain(stream, device_buffer, buffer_size, logdev->gain);"
    mixed = "                    const int br = SDL_GetAudioStreamDataAdjustGain(stream, device->work_buffer, work_buffer_size, logdev->gain);"
    if not all(original.count(needle) == 1 for needle in [before, simple, mixed]):
        raise SystemExit("Unexpected playback mixer layout")
    text = original.replace(before, (HERE / "stream.inc").read_text(encoding="utf-8") + "\n" + before)
    text = text.replace(simple, """            const bool omega_paused = SDL_GetAtomicInt(&logdev->paused) != 0;
            const int br = omega_paused ? 0 : SDL_GetAudioStreamDataAdjustGain(stream, device_buffer, buffer_size, logdev->gain);
            if (!omega_paused)
                omega_read_result(stream, buffer_size, br, SDL_AUDIO_FRAMESIZE(device->spec), device->spec.freq);""")
    text = text.replace(mixed, mixed + "\n"
                        "                    omega_read_result(stream, work_buffer_size, br, SDL_AUDIO_FRAMESIZE(outspec), outspec.freq);")
    return original, text
