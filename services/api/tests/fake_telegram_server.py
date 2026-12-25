"""A stand-in for Telegram's Bot API, for signing in without a bot or an account.

    python tests/fake_telegram_server.py            (listens on 127.0.0.1:9912)

Point the API at it:  TELEGRAM_API_URL=http://127.0.0.1:9912 TELEGRAM_BOT_TOKEN=stand-in

Someone writing to the bot is  POST /press {"text": "/start uz-...", "from": {"first_name": "Ali"}}
and the answer is what the bot wrote back to them: {"text": "..."}, or null after three seconds.

Like the real one, it brings messages to the address the bot gave it (a webhook), if it gave one.
"""

import json
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "stand-in"
BOT = {"id": 1, "is_bot": True, "first_name": "Stand-in", "username": "standin_bot"}
PERSON = {"id": 7001, "is_bot": False, "first_name": "Ali", "language_code": "en"}


class FakeTelegram:
    def __init__(self, port: int = 0):
        self.failure: dict | None = None  # what every call of the bot answers, while set
        self.hold = 1.0  # seconds a question about news stays open; the real one waits longer
        self.calls: list[str] = []
        self.webhook: dict | None = None  # what the bot said with setWebhook
        self._updates: list[dict] = []
        self._sent: list[dict] = []
        self._count = 0
        self._changed = threading.Condition()
        self._server = ThreadingHTTPServer(("127.0.0.1", port), self._handler())
        self._server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._server.server_port}"

    def __enter__(self):
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self._server.shutdown()
        self._server.server_close()

    def serve_forever(self) -> None:
        self._server.serve_forever()

    def press(self, text: str, chat: str = "private", wait: float = 3, **sender) -> str | None:
        """Someone writes `text` to the bot. Returns the bot's answer to them."""
        sender = PERSON | sender
        with self._changed:
            self._count += 1
            before = len(self._sent)
            update = {
                "update_id": self._count,
                "message": {
                    "message_id": self._count,
                    "date": int(time.time()),
                    "chat": {"id": sender["id"], "type": chat},
                    "from": sender,
                    "text": text,
                },
            }
            if self.webhook:
                answer = self.bring(update)
                assert not answer or answer["chat_id"] == sender["id"]
                return answer.get("text")
            self._updates.append(update)
            self._changed.notify_all()

            def answers():
                return [m["text"] for m in self._sent[before:] if m["chat_id"] == sender["id"]]

            return answers()[0] if self._changed.wait_for(answers, wait) else None

    def bring(self, update: dict) -> dict:
        """Calls the webhook. Its answer may be a message to send."""
        request = urllib.request.Request(
            self.webhook["url"],
            json.dumps(update).encode(),
            {
                "Content-Type": "application/json",
                "X-Telegram-Bot-Api-Secret-Token": self.webhook["secret_token"],
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    def _answer(self, method: str, asked: dict):
        self.calls.append(method)
        if self.failure:
            return self.failure
        if method == "getMe":
            return {"ok": True, "result": BOT}
        if method == "setWebhook":
            self.webhook = asked
            return {"ok": True, "result": True}
        if method == "sendMessage":
            with self._changed:
                self._sent.append(asked)
                self._changed.notify_all()
            return {"ok": True, "result": {"message_id": len(self._sent)}}
        if method == "getUpdates" and self.webhook:
            return {"ok": False, "error_code": 409, "description": "Conflict: webhook is active"}
        if method == "getUpdates":
            with self._changed:
                self._updates = [u for u in self._updates if u["update_id"] >= asked["offset"]]
                self._changed.wait_for(lambda: self._updates, min(asked["timeout"], self.hold))
                return {"ok": True, "result": list(self._updates)}
        return {"ok": False, "error_code": 404, "description": "Not Found"}

    def _handler(self):
        telegram = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                asked = json.loads(self.rfile.read(int(self.headers["content-length"])))
                first, _, method = self.path.strip("/").partition("/")
                if first == "press":
                    answer = {"text": telegram.press(asked["text"], **asked.get("from", {}))}
                elif first == f"bot{TOKEN}":
                    answer = telegram._answer(method, asked)
                else:
                    answer = {"ok": False, "error_code": 401, "description": "Unauthorized"}
                data = json.dumps(answer).encode()
                try:
                    self.send_response(answer.get("error_code", 200))
                    self.send_header("content-type", "application/json")
                    self.send_header("content-length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except ConnectionError:
                    pass  # the API stopped while it was waiting for news

            def log_message(self, *args):
                pass

        return Handler


if __name__ == "__main__":
    FakeTelegram(int(sys.argv[1]) if len(sys.argv) > 1 else 9912).serve_forever()
