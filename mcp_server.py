import json
import sys

from tools import READ_ONLY_TOOL_DEFINITIONS, run_tool

PROTOCOL_VERSION = "2026-07-28"
VERSION_KEY = "io.modelcontextprotocol/protocolVersion"
CAPABILITIES_KEY = "io.modelcontextprotocol/clientCapabilities"
SERVER_INFO_KEY = "io.modelcontextprotocol/serverInfo"
SERVER_INFO = {"name": "mini-review", "version": "0.1.0"}
CACHE_FIELDS = {"ttlMs": 300_000, "cacheScope": "public"}

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
UNSUPPORTED_VERSION = -32022


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code = code
        self.data = data


def discover(params):
    return {"supportedVersions": [PROTOCOL_VERSION], "capabilities": {"tools": {}}, **CACHE_FIELDS}


def list_tools(params):
    mcp_tools = [
        {
            "name": tool["name"],
            "description": tool["description"],
            "inputSchema": tool["input_schema"],
            "annotations": {"readOnlyHint": True},
        }
        for tool in READ_ONLY_TOOL_DEFINITIONS
    ]
    return {"tools": mcp_tools, **CACHE_FIELDS}


def call_tool(params):
    name = params.get("name")
    arguments = params.get("arguments", {})
    if name not in [tool["name"] for tool in READ_ONLY_TOOL_DEFINITIONS]:
        raise RpcError(INVALID_PARAMS, f"Unknown tool: {name}")
    if not isinstance(arguments, dict):
        raise RpcError(INVALID_PARAMS, "arguments must be an object")

    tool_result = run_tool({"id": name, "name": name, "input": arguments})
    return {
        "content": [{"type": "text", "text": tool_result["content"]}],
        "isError": tool_result.get("is_error", False),
    }


METHODS = {
    "server/discover": discover,
    "tools/list": list_tools,
    "tools/call": call_tool,
}


def reject_version(requested_version):
    raise RpcError(
        UNSUPPORTED_VERSION,
        "Unsupported protocol version",
        {"supported": [PROTOCOL_VERSION], "requested": requested_version},
    )


def require_supported_version(params):
    meta = params.get("_meta") or {}
    if VERSION_KEY not in meta or CAPABILITIES_KEY not in meta:
        raise RpcError(INVALID_PARAMS, f"_meta must contain {VERSION_KEY} and {CAPABILITIES_KEY}")
    if meta[VERSION_KEY] != PROTOCOL_VERSION:
        reject_version(meta[VERSION_KEY])


def handle_request(request):
    method = request["method"]
    params = request.get("params") or {}
    if method == "initialize":
        reject_version(params.get("protocolVersion"))
    if method not in METHODS:
        raise RpcError(METHOD_NOT_FOUND, f"Method not found: {method}")

    require_supported_version(params)
    result = METHODS[method](params)
    return {"resultType": "complete", **result, "_meta": {SERVER_INFO_KEY: SERVER_INFO}}


def handle_line(line):
    request_id = None
    try:
        request = json.loads(line)
        if not isinstance(request, dict) or "method" not in request:
            raise RpcError(INVALID_REQUEST, "Invalid request")
        if "id" not in request:
            return None
        request_id = request["id"]
        return {"jsonrpc": "2.0", "id": request_id, "result": handle_request(request)}
    except json.JSONDecodeError:
        error = {"code": PARSE_ERROR, "message": "Parse error"}
    except RpcError as rpc_error:
        error = {"code": rpc_error.code, "message": str(rpc_error)}
        if rpc_error.data:
            error["data"] = rpc_error.data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def main():
    for line in sys.stdin:
        response = handle_line(line)
        if response is not None:
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
