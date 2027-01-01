// SPDX-License-Identifier: MIT
// Native test for the exact observer source with a model of the relevant driver fields.
#include <cassert>
#include <cstdio>

struct TestDriver {
    bool running = true;
    int framebufferCount = 3;
    int frontIndex = 0;
    int queuedIndex[3] = {2, 0, 1};
    unsigned framesFinished = 0;
    unsigned framesShown = 0;
    unsigned verticalBlankCount = 0;
} driver;
#include "observe.inc"

static void consume(int slot, bool select)
{
    if (select)
        OmegaSelected(slot);
    ++driver.verticalBlankCount;
    driver.frontIndex = driver.queuedIndex[slot];
    ++driver.framesShown;
    OmegaConsumed(slot);
}

int main()
{
    driver.running = false;
    assert(!omega_next_frame() && !omega_frame_vblank(1));
    driver.running = true;
    driver.framebufferCount = 1;
    assert(!omega_next_frame() && !omega_frame_vblank(1));
    driver.framebufferCount = 3;
    const unsigned first = omega_next_frame();
    assert(first == 1 && !omega_frame_vblank(first));
    // Swap with no increment is never accepted by the application.
    assert(omega_next_frame() != first + 1);
    // Graphics may finish before CPU advances framesFinished.
    consume(0, true);
    driver.framesFinished++;
    assert(omega_next_frame() == first + 1 && omega_frame_vblank(first) == 1);
    driver.verticalBlankCount += 2;
    driver.framesFinished++;
    assert(!omega_frame_vblank(2));
    consume(1, false);
    assert(!omega_frame_vblank(2)); // polled queue consumption, no hardware write
    driver.framesFinished++;
    consume(2, true);
    assert(omega_frame_vblank(3) == 5);
    // A stale receipt cannot survive a missed blank, slot or index mismatch.
    OmegaSelected(0);
    ++driver.verticalBlankCount;
    consume(0, false);
    assert(!omega_frame_vblank(++driver.framesFinished));
    OmegaSelected(1);
    consume(2, false);
    assert(!omega_frame_vblank(++driver.framesFinished));
    OmegaSelected(1);
    driver.queuedIndex[1] = 2;
    consume(1, false);
    assert(!omega_frame_vblank(++driver.framesFinished));
    driver.queuedIndex[1] = 0;
    for (unsigned i = 7; i <= 65536; ++i) {
        const unsigned before = omega_next_frame();
        driver.framesFinished++;
        assert(before == i && omega_next_frame() == before + 1);
        consume((i-1)%3, true);
        assert(omega_frame_vblank(i) == i + 3);
    }
    assert(omega_frame_vblank(1) == 1);
    driver.framesFinished++;
    consume(1, true);
    assert(!omega_frame_vblank(1) && omega_frame_vblank(65537) == 65540);
    assert(!omega_frame_vblank(0) && !omega_frame_vblank(65538));
    // A fresh driver session may start its serial sequence over.
    driver = TestDriver{};
    assert(!omega_frame_vblank(3));
    for (int i=0; i<3; ++i) {
        driver.framesFinished++;
        consume(i, false);
        assert(!omega_frame_vblank(i+1));
    }
    std::puts("PASS paired and unobserved flips, 65536 entries, wrap, restart, single buffer");
}
