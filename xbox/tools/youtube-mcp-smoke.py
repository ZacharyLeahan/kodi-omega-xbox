"""Exercise YouTube MCP on a dedicated, idle Omega test session.

Set MUSE_MCP_AUTH to the complete Authorization header value.
Example for the xemu test forwarding on this workstation
    python xbox/tools/youtube-mcp-smoke.py http://127.0.0.1:48963/mcp --host 10.0.2.15:8080

Plays a public speech, seeks, pauses and stops. No model or provider key needed.
"""

import argparse
from pathlib import Path
import runpy
import time

Server = runpy.run_path(str(Path(__file__).with_name("muse-smoke.py")))["Server"]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def run(server):
    def tool(name, action, **args):
        start = time.monotonic()
        result = server.call("tools/call", {"name": name, "arguments": {"action": action, **args}})
        print(f"{name}.{action}   {time.monotonic() - start:.3f}s", flush=True)
        check(not result.get("isError"), f"Failed {name}.{action}")
        return result["structuredContent"]

    def status():
        return tool("media", "now_playing")

    def verify(state, minimum=0, maximum=1000):
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            current = status()
            if current["state"] == state:
                if state == "idle":
                    return
                check(current.get("video_id") == video_id, "Unexpected active video")
                elapsed = current["elapsed_seconds"]
                if minimum <= elapsed <= maximum:
                    print(f"{state} at {elapsed:.3f}s", flush=True)
                    return elapsed
            time.sleep(0.35)
        raise ValueError(f"Did not reach {state} within the expected interval")

    tools = {t["name"]: t for t in server.call("tools/list")["tools"]}
    actions = tools["youtube"]["inputSchema"]["properties"]["action"]["enum"]
    check(set(actions) == {"search", "trending_gaming", "channel", "related", "subscriptions", "feed", "subscribe", "unsubscribe", "play", "seek", "stop"}, "Missing YouTube actions")
    check(status()["state"] == "idle", "The test requires an idle player")
    for args in [
        {"action": "search", "query": "  "},
        {"action": "channel", "channel_id": "not-a-channel"},
        {"action": "related", "video_id": "https://example.invalid/"},
        {"action": "subscriptions", "query": "test"},
        {"action": "feed", "limit": 26},
        {"action": "search", "query": "test", "limit": 0},
        {"action": "play", "video_id": "https://example.invalid/"},
    ]:
        try:
            server.call("tools/call", {"name": "youtube", "arguments": args})
        except ValueError as e:
            if e.args[0]["code"] != -32602:
                raise
        else:
            raise ValueError("Accepted invalid arguments")
    channels = tool("youtube", "subscriptions")["channels"]
    feed = tool("youtube", "feed", limit=3)["videos"]
    check(all(v["channel_id"] in {c["channel_id"] for c in channels} for v in feed),
          "Feed contains an unsubscribed channel")
    if not channels:
        check(not feed, "Empty subscriptions should give an empty feed")
    for action, key in (("trending_gaming", {}), ("channel", {"channel_id": "UC4CsqctrGOn4NTz09sAhXwQ"}),
                        ("related", {"video_id": "UztpHh_xsAg"})):
        videos = tool("youtube", action, limit=2, **key)["videos"]
        check(0 < len(videos) <= 2, f"Unexpected {action} page size")
        for video in videos:
            check(video["thumbnail"] == f"https://i.ytimg.com/vi/{video['video_id']}/mqdefault.jpg",
                  "Thumbnail does not match video")
            check(len(video["channel_id"]) == 24, "Missing channel ID")
            if action == "channel":
                check(video["channel_id"] == key["channel_id"], "Wrong channel")
    search = tool("youtube", "search", query="Steve Jobs Stanford 2005", limit=5)
    check(0 < len(search["videos"]) <= 5, "Unexpected search size")
    video_id = "UF8uR6Z6KLc"
    row = next((r for r in search["videos"] if r["video_id"] == video_id), None)
    check(row is not None, "Stanford speech missing from live results")
    check(len(row["channel_id"]) == 24, "Search result missing channel")
    print(row, flush=True)
    check(status()["state"] == "idle", "Search interrupted the TV")
    started = tool("youtube", "play", video_id=row["video_id"])
    try:
        check(started["video_id"] == video_id, "Wrong play response")
        verify("playing", 0.1, 15)
        for action in ["seek", "stop"]:
            args = {"action": action, "video_id": "jNQXAC9IVRw"}
            if action == "seek":
                args["seconds"] = 1
            result = server.call("tools/call", {"name": "youtube", "arguments": args})
            check(result.get("isError"), "Stale control was accepted")
        tool("youtube", "seek", video_id=video_id, seconds=540)
        # A seek can set the displayed time before the decoder resumes.
        first = verify("playing", 540.4, 548)
        tool("youtube", "search", query="Me at the zoo", limit=1)
        time.sleep(1)
        verify("playing", first + 0.5, 560)
        tool("media", "pause")
        paused = verify("paused")
        time.sleep(1.5)
        verify("paused", paused - 0.1, paused + 0.1)
        tool("media", "resume")
        verify("playing", paused + 0.4)
        tool("youtube", "seek", video_id=video_id, seconds=180)
        verify("playing", 180.4, 188)
    finally:
        if status().get("video_id") == video_id:
            tool("youtube", "stop", video_id=video_id)
    verify("idle")
    print("PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint")
    parser.add_argument("--host", help="Guest HTTP authority when using xemu port forwarding")
    args = parser.parse_args()
    run(Server(args.endpoint, host=args.host))
