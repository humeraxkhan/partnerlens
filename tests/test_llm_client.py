"""Check the model client against a tiny local server that imitates a model."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from partnerlens import assistant, build, llm


class FakeModel(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        sql_step = "SELECT statement" in body["messages"][0]["content"]
        text = '{"sql": "SELECT COUNT(*) FROM partners"}' if sql_step else "There are 9."
        reply = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args):
        pass


def test_full_path_over_http(monkeypatch):
    build.main()
    server = HTTPServer(("127.0.0.1", 0), FakeModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("PARTNERLENS_LLM_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("PARTNERLENS_LLM_MODEL", "fake")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    result = assistant.ask("How many partners are there?", llm.from_environment(), log=False)
    server.shutdown()
    assert result["rows"] == [[9]] and result["answer"] == "There are 9."
