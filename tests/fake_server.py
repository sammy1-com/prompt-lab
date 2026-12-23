"""Tiny fake OpenAI-compatible server (non-streaming) for the tests and the demo screenshot."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


def reply_for(user_text):
    t = user_text.lower()
    if "json" in t:
        return '```json\n{"city": "Nairobi", "country": "Kenya"}\n```'
    if "capital of france" in t:
        return "The capital of France is Paris."
    if "capital of japan" in t:
        return "I think it is Kyoto."  # deliberately wrong so the report has a failure
    if "summarise" in t:
        return "Short version: the harbour is quiet in winter and busy in summer."
    return "I am not sure."


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(size))
        self.server.requests.append({"path": self.path, "body": body, "auth": self.headers.get("Authorization")})
        if self.path.endswith("/chat/completions") and not self.server.fail:
            user = body["messages"][-1]["content"]
            data = {"choices": [{"message": {"role": "assistant", "content": reply_for(user)}}]}
            code = 200
        else:
            data, code = {"error": "boom"}, 500
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def start(port=0, fail=False):
    srv = HTTPServer(("127.0.0.1", port), Handler)
    srv.requests = []
    srv.fail = fail
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    s = start(8765)
    print("fake server on http://127.0.0.1:8765/v1")
    threading.Event().wait()
