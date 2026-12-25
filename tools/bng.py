"""Tiny client for BeamNG's built-in MCP server. Standard library only.

py -3.12 tools/bng.py lua "return 1+1"      run Lua in the game engine
py -3.12 tools/bng.py <tool> ['{"json":1}'] call any MCP tool
"""

import json
import sys
import urllib.request

URL = "http://127.0.0.1:29292/mcp"


def rpc(method, params=None, timeout=20):
    body = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    ).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        msg = json.load(r)
    if "error" in msg:
        raise RuntimeError(msg["error"])
    return msg["result"]


def call(tool, **args):
    res = rpc("tools/call", {"name": tool, "arguments": args})
    text = "\n".join(c.get("text", "<image>") for c in res["content"])
    if res.get("isError"):
        raise RuntimeError(text)
    return text


def lua(code):
    return call("run_lua", code=code)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] == "lua":
        print(lua(sys.argv[2]))
    else:
        print(call(sys.argv[1], **(json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})))
