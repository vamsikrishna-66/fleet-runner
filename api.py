from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from redis import RedisError
from queue_store import history, submit


class API(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory="dist", **kwargs)

    def reply(self, status, value):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/jobs":
            return super().do_GET()
        try:
            self.reply(200, history())
        except RedisError:
            self.reply(503, "Redis unavailable")

    def do_POST(self):
        if not self.path.startswith("/jobs/") or self.headers.get("X-Fleet") != "1":
            return self.reply(400, "use POST /jobs/task with X-Fleet: 1")
        try:
            self.reply(202, submit(self.path[6:]))
        except ValueError:
            self.reply(400, "unknown test")
        except RedisError:
            self.reply(503, "Redis unavailable")


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), API).serve_forever()
