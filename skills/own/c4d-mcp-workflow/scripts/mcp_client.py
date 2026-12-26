"""Minimal MCP client for Cinema 4D's built-in MCP server (Streamable HTTP).

Standard library only. The auth token is read from Cinema 4D's own token file
and is never printed.

Environment:
    C4D_MCP_ENDPOINT    default http://127.0.0.1:5556/mcp
    C4D_MCP_TOKEN_FILE  default: newest Maxon/*/prefs/mcp/token under the user's
                        roaming profile directory (auto-discovered)

Usage:
    python mcp_client.py init
    python mcp_client.py ping
    python mcp_client.py tools
    python mcp_client.py schema <tool_name>
    python mcp_client.py call <tool_name> [@args.json | '<json>']
    python mcp_client.py py <script.py> [timeout_seconds]
    python mcp_client.py render <output_path> [frame]
"""

import glob
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = "http://127.0.0.1:5556/mcp"
PROTOCOL_VERSION = "2025-06-18"


def find_token_file():
    explicit = os.environ.get("C4D_MCP_TOKEN_FILE")
    if explicit:
        return explicit
    pattern = os.path.join(
        os.path.join(os.path.expanduser("~"), "AppData", "Roaming"),
        "Maxon",
        "*",
        "prefs",
        "mcp",
        "token",
    )
    candidates = glob.glob(pattern)
    if not candidates:
        raise SystemExit(
            "no token file found; set C4D_MCP_TOKEN_FILE or enable "
            "Preferences > MCP > Allow MCP Server in Cinema 4D"
        )
    return max(candidates, key=os.path.getmtime)


class Client:
    def __init__(self, endpoint=None, token_file=None):
        self.endpoint = endpoint or os.environ.get("C4D_MCP_ENDPOINT", DEFAULT_ENDPOINT)
        path = token_file or find_token_file()
        with open(path, encoding="utf-8") as handle:
            self.token = handle.read().strip()
        self.session = None
        self._id = 0
        # A loopback endpoint must never go through a proxy.
        urllib.request.install_opener(
            urllib.request.build_opener(urllib.request.ProxyHandler({}))
        )

    def _post(self, payload):
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(self.endpoint, data=data, method="POST")
        request.add_header("Content-Type", "application/json")
        request.add_header("Accept", "application/json, text/event-stream")
        request.add_header("Authorization", "Bearer " + self.token)
        if self.session:
            request.add_header("Mcp-Session-Id", self.session)
        try:
            with urllib.request.urlopen(request, timeout=900) as response:
                session = response.headers.get("Mcp-Session-Id")
                if session:
                    self.session = session
                content_type = response.headers.get("Content-Type", "")
                if response.status == 202:
                    return []
                body = response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:800]
            raise SystemExit("HTTP %s: %s" % (exc.code, detail))
        except urllib.error.URLError as exc:
            raise SystemExit(
                "cannot reach %s (%s). Is Cinema 4D running with "
                "Preferences > MCP > Allow MCP Server enabled?" % (self.endpoint, exc)
            )

        if "text/event-stream" not in content_type:
            return [json.loads(body)] if body.strip() else []

        messages = []
        current = []
        for line in body.replace("\r\n", "\n").split("\n"):
            if not line:
                if current:
                    messages.append("\n".join(current))
                    current = []
                continue
            if line.startswith("data:"):
                current.append(line[len("data:"):].lstrip())
        if current:
            messages.append("\n".join(current))
        return [json.loads(item) for item in messages]

    def _next_id(self):
        self._id += 1
        return self._id

    def request(self, method, params=None):
        payload = {"jsonrpc": "2.0", "id": self._next_id(), "method": method}
        if params is not None:
            payload["params"] = params
        for message in self._post(payload):
            if message.get("id") == payload["id"]:
                if "error" in message:
                    raise SystemExit(
                        "RPC error: " + json.dumps(message["error"], ensure_ascii=False)
                    )
                return message.get("result")
        return None

    def notify(self, method, params=None):
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._post(payload)

    def initialize(self):
        result = self.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "c4d-mcp-skill", "version": "1.0"},
            },
        )
        self.notify("notifications/initialized")
        return result

    def tools(self):
        return self.request("tools/list", {}) or {}

    def call(self, name, arguments=None):
        return self.request("tools/call", {"name": name, "arguments": arguments or {}})


def _load_arguments(raw):
    if raw is None:
        return {}
    if raw.startswith("@"):
        with open(raw[1:], encoding="utf-8-sig") as handle:
            return json.load(handle)
    return json.loads(raw)


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    command = argv[0]
    client = Client()

    if command == "init":
        print(json.dumps(client.initialize(), ensure_ascii=False, indent=2))
        return 0

    client.initialize()

    if command == "ping":
        print(json.dumps(client.call("ping"), ensure_ascii=False, indent=2))
    elif command == "tools":
        tools = client.tools().get("tools", [])
        print("TOOL_COUNT=%d" % len(tools))
        for tool in tools:
            print(tool.get("name"))
    elif command == "schema":
        name = argv[1]
        for tool in client.tools().get("tools", []):
            if tool.get("name") == name:
                print(json.dumps(tool, ensure_ascii=False, indent=2))
                return 0
        raise SystemExit("no such tool: %s" % name)
    elif command == "call":
        name = argv[1]
        arguments = _load_arguments(argv[2] if len(argv) > 2 else None)
        print(json.dumps(client.call(name, arguments), ensure_ascii=False, indent=2))
    elif command == "py":
        with open(argv[1], encoding="utf-8-sig") as handle:
            code = handle.read()
        timeout = float(argv[2]) if len(argv) > 2 else 300.0
        print(
            json.dumps(
                client.call("exec_python", {"code": code, "timeout_seconds": timeout}),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif command == "render":
        output_path = argv[1]
        frame = int(argv[2]) if len(argv) > 2 else 0
        started = client.call(
            "start_render",
            {"frame": frame, "output_path": output_path, "overwrite": True},
        )
        print("START " + json.dumps(started, ensure_ascii=False))
        begin = time.time()
        last = None
        while time.time() - begin < 900:
            time.sleep(4)
            status = client.call("get_render_status", {})
            structured = (status or {}).get("structuredContent")
            key = json.dumps(structured, ensure_ascii=False, sort_keys=True)
            if key != last:
                print("STATUS %.0fs %s" % (time.time() - begin, key))
                last = key
            if isinstance(structured, dict):
                threaded = structured.get("threaded_render")
                if isinstance(threaded, dict):
                    if threaded.get("state") in ("finished", "error", "stopped", "cancelled"):
                        break
                elif structured.get("rendering") is False:
                    break
        print("ELAPSED %.1f" % (time.time() - begin))
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
