import os
from http.server import ThreadingHTTPServer

from main import Handler


class AzureHandler(Handler):
    def local_host(self):
        name = os.getenv("CONTAINER_APP_NAME", "")
        suffix = os.getenv("CONTAINER_APP_ENV_DNS_SUFFIX", "")
        expected = f"{name}.{suffix}".lower() if name and suffix else ""
        host = self.headers.get("Host", "").lower()
        return super().local_host() or bool(
            expected and host in {expected, f"{expected}:443"}
        )

    def send_data(self, status, content_type, body):
        if content_type.startswith("text/html"):
            notice = b"Images and camera frames are sent to the AbilityBridge server for analysis."
            body = body.replace(b"Images are processed on this device.", notice)
            body = body.replace(b"Images stay on this device.", notice)
        super().send_data(status, content_type, body)


if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", 8000), AzureHandler) as server:
        server.serve_forever()
