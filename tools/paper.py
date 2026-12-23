"""Talks to the Paper design app on this computer, which has to be open.

    python3 tools/paper.py                       list the tools
    python3 tools/paper.py --schema <tool>       how one is called
    python3 tools/paper.py <tool> '<json>'       call it; use - to read the JSON from stdin

Pictures in an answer are saved to the folder in $PAPER_OUT, or the system's temporary one.
"""

import base64
import json
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

URL = "http://127.0.0.1:29979/mcp"


class Paper:
    def __init__(self) -> None:
        self._session, self._id = None, 0
        client = {"name": "futures", "version": "1"}
        about = {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": client}
        self.about = self.ask("initialize", about)
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, message: dict) -> str:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        request = urllib.request.Request(URL, json.dumps(message).encode(), headers)
        with urllib.request.urlopen(request, timeout=60) as answer:
            self._session = answer.headers.get("Mcp-Session-Id") or self._session
            return answer.read().decode()

    def ask(self, method: str, params: dict) -> dict:
        self._id += 1
        message = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}
        text = self._send(message)
        lines = [line[6:] for line in text.splitlines() if line.startswith("data: ")] or [text]
        found = next(one for one in map(json.loads, lines) if one.get("id") == self._id)
        if "error" in found:
            sys.exit(f"Paper: {found['error']['message']}")
        return found["result"]


def main() -> None:
    arguments = sys.argv[1:]
    try:
        paper = Paper()
    except OSError:
        sys.exit("Paper does not answer. Open the app and the file, then try again.")
    if not arguments or arguments[0] == "--schema":
        for tool in paper.ask("tools/list", {})["tools"]:
            if not arguments:
                print(f"{tool['name']}: {tool['description'].splitlines()[0][:150]}")
            elif tool["name"] == arguments[1]:
                print(tool["description"], json.dumps(tool["inputSchema"], indent=1), sep="\n")
        return
    given = arguments[1] if len(arguments) > 1 else "{}"
    given = json.loads(sys.stdin.read() if given == "-" else given)
    answer = paper.ask("tools/call", {"name": arguments[0], "arguments": given})
    for part in answer["content"]:
        if part["type"] == "image":
            folder = Path(os.environ.get("PAPER_OUT", tempfile.gettempdir()))
            path = folder / f"paper-{time.time_ns()}.{part['mimeType'].split('/')[-1]}"
            path.write_bytes(base64.b64decode(part["data"]))
            print(path)
        else:
            print(part.get("text", part))
    if answer.get("isError"):
        sys.exit(1)


if __name__ == "__main__":
    main()
