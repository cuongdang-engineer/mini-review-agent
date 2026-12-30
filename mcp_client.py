import json
import subprocess
import threading
from contextlib import suppress
from queue import Empty, Queue

PROTOCOL_VERSION = "2026-07-28"
REQUEST_META = {
    "io.modelcontextprotocol/protocolVersion": PROTOCOL_VERSION,
    "io.modelcontextprotocol/clientInfo": {"name": "mini-review-agent", "version": "0.1.0"},
    "io.modelcontextprotocol/clientCapabilities": {},
}
REQUEST_TIMEOUT_SECONDS = 90
SHUTDOWN_TIMEOUT_SECONDS = 5


class McpError(Exception):
    pass


class McpConnectionError(Exception):
    pass


class McpClient:
    def __init__(self, server_command, environment=None):
        self.server_command = server_command
        self.environment = environment
        self.last_request_id = 0
        self.received_lines = Queue()

    def __enter__(self):
        self.process = subprocess.Popen(
            self.server_command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=self.environment,
        )
        threading.Thread(target=self.read_server_output, daemon=True).start()
        return self

    def __exit__(self, *exception_details):
        with suppress(BrokenPipeError):
            self.process.stdin.close()
        try:
            self.process.wait(SHUTDOWN_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def read_server_output(self):
        for line in self.process.stdout:
            self.received_lines.put(line)
        self.received_lines.put(None)

    def send_request(self, method, params=None):
        self.last_request_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self.last_request_id,
            "method": method,
            "params": {**(params or {}), "_meta": REQUEST_META},
        }
        try:
            self.process.stdin.write(json.dumps(request) + "\n")
            self.process.stdin.flush()
        except BrokenPipeError:
            raise McpConnectionError("the MCP server stopped") from None
        return self.wait_for_result(self.last_request_id)

    def wait_for_result(self, request_id):
        while True:
            try:
                line = self.received_lines.get(timeout=REQUEST_TIMEOUT_SECONDS)
            except Empty:
                raise McpConnectionError(f"no answer after {REQUEST_TIMEOUT_SECONDS} seconds") from None
            if line is None:
                raise McpConnectionError("the MCP server stopped")

            response = json.loads(line)
            if response.get("id") != request_id:
                continue
            if "error" in response:
                raise McpError(response["error"]["message"])
            if response["result"].get("resultType") != "complete":
                raise McpError("this client supports only complete results")
            return response["result"]

    def list_tool_definitions(self):
        return [
            {
                "name": tool["name"],
                "description": tool["description"],
                "input_schema": tool["inputSchema"],
            }
            for tool in self.send_request("tools/list")["tools"]
        ]

    def run_tool(self, tool_use):
        tool_result = {"type": "tool_result", "tool_use_id": tool_use["id"]}
        try:
            result = self.send_request("tools/call", {"name": tool_use["name"], "arguments": tool_use["input"]})
        except McpError as error:
            tool_result["content"] = f"McpError: {error}"
            tool_result["is_error"] = True
            return tool_result

        tool_result["content"] = "\n".join(block["text"] for block in result["content"] if block["type"] == "text")
        if result.get("isError"):
            tool_result["is_error"] = True
        return tool_result
