"""Host comparison. Arguments are the reference checkout and native test executable."""
import ast
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import timeit
from invidious_fixture import INFO, ROWS

router = Path(sys.argv[1]) / "resources/lib/router.py"
fn = next(node for node in ast.parse(router.read_text(encoding="utf8")).body
          if isinstance(node, ast.FunctionDef) and node.name == "find_stream")
namespace = {}
exec(compile(ast.Module([fn], type_ignores=[]), str(router), "exec"), namespace)
find_stream = namespace["find_stream"]
listing, metadata = json.dumps(ROWS), json.dumps(INFO)


def once():
    videos = [(v["videoId"], v["title"], v["author"]) for v in json.loads(listing)]
    stream = find_stream(json.loads(metadata)["formatStreams"], "360p")
    if len(videos) != 20 or stream != "/videoplayback?height=360":
        raise ValueError("Unexpected result")


with tempfile.TemporaryDirectory() as directory:
    a, b = Path(directory) / "list.json", Path(directory) / "info.json"
    a.write_text(listing)
    b.write_text(metadata)
    subprocess.run([sys.argv[2], a, b], check=True)
    print("Python median us", statistics.median(timeit.repeat(once, repeat=11, number=1000)) * 1000)
