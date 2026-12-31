"""Loopback-only Invidious fixture. Pass a generated H.264/AAC sample as argv[1]."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit

ROWS = [{"type": "video", "title": f"Xbox playback test {i + 1}", "author": "Omega",
         "videoId": f"Xbox_{i:06d}"} for i in range(20)]
INFO = {"formatStreams": [
    {"resolution": f"{h}p", "type": 'video/mp4; codecs="avc1.42001E, mp4a.40.2"',
     "url": f"/videoplayback?height={h}"} for h in (720, 240, 360)]}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = urlsplit(self.path).path
        start = 0
        status = 200
        print(time.monotonic(), self.path, self.headers.get("Range"), flush=True)
        if route in ("/api/v1/search", "/api/v1/trending", "/api/v1/popular"):
            data = json.dumps(ROWS).encode()
        elif re.fullmatch("/api/v1/videos/Xbox_[0-9]{6}", route):
            data = json.dumps(INFO).encode()
        elif self.path == "/videoplayback?height=360":
            data = self.server.video
            if "Range" in self.headers:
                match = re.fullmatch(r"bytes=(\d+)-", self.headers["Range"])
                if not match or int(match[1]) >= len(data):
                    return self.send_error(416)
                start = int(match[1])
                status = 206
        else:
            return self.send_error(404)
        self.send_response(status)
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{len(data)-1}/{len(data)}")
        self.send_header("Content-Type", "video/mp4" if route == "/videoplayback" else "application/json")
        self.send_header("Content-Length", str(len(data) - start))
        self.end_headers()
        self.wfile.write(data[start:])


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 48975), Handler) as server:
        server.video = Path(sys.argv[1]).read_bytes()
        server.serve_forever()
