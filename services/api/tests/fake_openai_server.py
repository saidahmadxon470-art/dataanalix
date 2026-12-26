"""A stand-in for a model's host, for trying the analyst without a key or a bill. It answers as
OpenAI does (/responses) and as a host of open models does (/chat/completions).

    python tests/fake_openai_server.py            (listens on 127.0.0.1:9911)

Point the API at it, either way:
  AI_PROVIDER=openai OPENAI_API_KEY=anything OPENAI_MODEL=fake
  OPENAI_BASE_URL=http://127.0.0.1:9911/v1
or
  AI_PROVIDER=open_model OPEN_MODEL_API_KEY=anything OPEN_MODEL_NAME=fake
  OPEN_MODEL_BASE_URL=http://127.0.0.1:9911/v1

It is not an AI. It plans one fixed kind of question (the sum of the first number column per
first text column, the count of rows, or "unsupported" for questions containing "forecast"),
and explains with numbers taken from the results. Names in quotes become a filter on the first text
column, written as in the question: sales of "Onlayn" and "store". Use it to see the screens and
the flow.
"""

import json
import re
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

EMPTY = {
    "title": "", "columns": [], "column": None, "group_by": [], "measures": [], "period": None,
    "order": None, "limit": None, "first": None, "second": None, "filters": [],
}  # fmt: skip


def data_block(text: str, name: str) -> dict:
    match = re.search(rf"^{name} = (.*)$", text, re.MULTILINE)
    return json.loads(match.group(1)) if match else {}


def plan(user: str) -> dict:
    question = json.loads(re.search(r"^QUESTION: (.*)$", user, re.MULTILINE).group(1))
    if re.search("forecast|bashorat", question, re.IGNORECASE):
        return {"status": "unsupported", "message": "Forecasting is not supported.", "steps": [],
                "objective": "", "assumptions": []}  # fmt: skip
    columns = data_block(user, "dataset").get("columns", [])
    text = next((c for c in columns if c["type"] == "text"), None)
    number = next((c for c in columns if c["type"] in ("number", "integer", "decimal")), None)
    if text and number and "count" not in question.lower():
        step = EMPTY | {
            "kind": "aggregate", "title": f"{number['name']} by {text['name']}",
            "group_by": [{"column": text["index"], "period": None}],
            "measures": [{"fn": "sum", "column": number["index"]}], "order": "desc",
        }  # fmt: skip
    else:
        step = EMPTY | {
            "kind": "aggregate",
            "title": "Row count",
            "measures": [{"fn": "count", "column": None}],
        }
    if text and (names := re.findall('"(.+?)"', question)):
        step["filters"] = [{"column": text["index"], "op": "in", "values": names}]
    step = step | {
        "why": "Adds up the first number column for each value of the first text column."
    }
    return {"status": "ready", "message": "", "steps": [step],
            "objective": f"Answer: {question.strip()[:80]}",
            "assumptions": ["The first number column is the measure."]}  # fmt: skip


def explain(user: str) -> dict:
    results = data_block(user, "results")
    groups = (results[0].get("data") or {}).get("groups", []) if results else []
    if groups:
        best = groups[0]
        answer = f"The largest group is {best['key'][0]} with {best['values'][0]}."
    else:
        answer = "The calculation is shown above."
    return {"answer": answer, "method": "Calculated by the engine from the file.",
            "assumptions": ["Rows with missing values are left out."],
            "follow_ups": ["Which group is smallest?"]}  # fmt: skip


def answer(name: str, user: str) -> str:
    if name == "connection_check":
        return '{"ok": true}'
    return json.dumps(plan(user) if name == "analysis_plan" else explain(user))


def as_openai(body: dict) -> dict:
    user = next(m["content"] for m in body["input"] if m["role"] == "user")
    text = answer(body["text"]["format"]["name"], user)
    return {
        "id": "resp_fake", "status": "completed", "model": body["model"],
        "output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}],
        "usage": {"input_tokens": len(user) // 4, "output_tokens": 50},
    }  # fmt: skip


def as_open_model(body: dict) -> dict:
    """With the thoughts in front of the answer, as Google sends them for Gemma 4."""
    user = next(m["content"] for m in body["messages"] if m["role"] == "user")
    text = answer(body["response_format"]["json_schema"]["name"], user)
    message = {"role": "assistant", "content": f"<thought>One fixed plan.</thought>{text}"}
    asked = len(user) // 4
    return {
        "id": "chat_fake", "model": body["model"],
        "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": asked, "completion_tokens": 50, "total_tokens": asked + 55},
    }  # fmt: skip


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        chat = self.path.endswith("/chat/completions")
        data = json.dumps(as_open_model(body) if chat else as_openai(body)).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@contextmanager
def running():
    """The stand-in at a free port of this computer, for a test: the address to ask."""
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1"
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9911
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
