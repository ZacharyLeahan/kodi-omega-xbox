# SPDX-License-Identifier: GPL-2.0-or-later
"""No files or console connection. Exercise tags and fail-closed parsing."""
from report import summarize, HEAD, EVENT


def fixture(tag=0xa2, retired=1, misses=1, busy=1, slots=13, lost=0, slow=5700):
    h=[0]*64
    h[0],h[23],h[24],h[45],h[55]=0x464d4f31,5,lost,EVENT.size,2
    h[56]=(busy<<16)|misses
    h[62]=(tag<<24)|(slots<<16)|retired
    result=HEAD.pack(*h)
    for i,us in enumerate([310,333,5637,slow,5868]):
        result+=EVENT.pack(33333*i,i*33,0,0,0,i+1,i*2+1,us,0)
    return result


def reject(data):
    try:
        summarize(data)
    except ValueError:
        return
    raise AssertionError("accepted inconsistent trace")


if __name__=="__main__":
    test=summarize(fixture())
    assert test["mode"]=="retire" and test["retired"]==1 and test["slots"]==13
    assert test["no_bank_match"]==test["all_sets_busy"]==test["other_copy"]==1
    assert test["timing_inference_only"]["first64"]=="DDccc"
    assert summarize(fixture(tag=0xa1,retired=0))["mode"]=="control"
    assert summarize(fixture(0,0,0,0,0))["mode"]=="untagged"
    assert summarize(fixture(slow=1200))["timing_inference_only"] is None
    for bad in [fixture()[:-1],fixture(tag=0xa0),fixture(tag=0xa1),fixture(lost=1),
                fixture(misses=3),fixture(slots=0),fixture(slots=25),fixture(tag=0)]:
        reject(bad)
    print("PASS tagged counts, historical timing inference and invalid traces")
