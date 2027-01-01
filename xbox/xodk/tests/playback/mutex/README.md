# XODK mutex acquisition across preemption

Run from this directory with Python 3.9+ and a host GCC or Clang C++ driver. Set `XODK_SRC` to the root of an XODK **source checkout**. A packaged SDK lacks the implementation.

```sh
python3 check.py --sdk "$XODK_SRC" --cxx g++
```

The runner reads `src/runtime/c/cxx_threads.cpp` and `mutex-retry.patch`. It reconstructs both versions in a temporary directory and executes the extracted lock, trylock and unlock methods with mock queue events. It accepts the original or patched SDK, never modifies the checkout and requires no network or Xbox access. The patch is relative to the XODK root.

## Interleaving

1. An owner holds the mutex. A waiter fails its first compare-and-exchange. The owner releases just before the waiter takes the queue lock.
2. The waiter tests `held == 0`. A competitor preempts it before the store. The fast paths of both `lock` and `try_lock` can acquire without the queue lock.
3. The waiter stores 1 and reports success even though the competitor still owns the mutex. The host intentionally reproduces both two-owner cases.
4. Reset the expected value to zero and use another compare-and-exchange while holding the queue lock. If the contender wins, the waiter queues and receives ownership on unlock. If the waiter wins, trylock fails. The harness checks these three one-owner outcomes and the final release.

The host injects each scheduling point in sequence. No unsynchronized host threads or artificial delays are required. The patch leaves uncontended acquisition unchanged.

## Scope and provenance

The pinned [v0.1.16-BETA source](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/runtime/c/cxx_threads.cpp#L52-L89) and [development snapshot](https://github.com/kooscode/xodk/blob/c5199f9ac0d7216e5275cc140d03e657b8495ab5/src/runtime/c/cxx_threads.cpp#L52-L89) have Git blob `ec407855dd0e61b0b24d9c55f4eaf370cb7ef88c`. Its LF-normalized SHA-256 is `649f589187de9abc8a03c849f2f09f04c6339ff9a4172e282f93d10be1d51a09`.

A separate i686 code check matched all 34 emitted code sections of the released `cxx_threads.cpp.o`. The Xbox build uses separate compare and store instructions. The proposed change affects lock and two inlined copies used by recursive mutexes and condition-variable reacquisition.

The test establishes a possible scheduling error. It cannot estimate frequency, identify a console freeze or verify real kernel handoff. Before making hardware claims, repeat the controlled ordering on a console and test recursive locks and condition-variable reacquisition.

The harness and proposed diff use the MIT license. The extracted routine bodies are copyright 2026 XODK contributors. See [the XODK license and notices](XODK-LICENSE.txt).
