"""OneBot v11 test sink for the conformance checker, never included in the plugin image."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if (
            self.path != "/send_group_msg"
            or self.headers.get("Authorization")
            or payload.get("group_id") != 123456
            or not payload.get("message")
            or "sample.txt" not in str(payload["message"])
            or "pushikoo://" in str(payload)
            or "/host/files/" in str(payload)
        ):
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status":"ok","retcode":0,"data":{"message_id":1}}')


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 3000), Handler).serve_forever()
