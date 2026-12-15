"""A stand-in for the OpenAI Responses API, for trying the analyst without a key or a bill.

    python tests/fake_openai_server.py            (listens on 127.0.0.1:9911)

Point the API at it:  AI_PROVIDER=openai OPENAI_API_KEY=anything OPENAI_MODEL=fake
OPENAI_BASE_URL=http://127.0.0.1:9911/v1

It is not an AI. It plans one fixed kind of question (the sum of the first number column per
first text column, the count of rows, or "unsupported" for questions containing "forecast"),
and explains with numbers taken from the results. Use it to see the screens and the flow.
"""

import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

EMPTY = {
    "title": "", "columns": [], "column": None, "group_by": [], "measures": [], "period": None,
    "order": None, "limit": None, "first": None, "second": None, "filters": [],
}  # fmt: skip


def data_block(text: str, name: str) -> dict:
    match = re.search(rf"^{name} = (.*)$", text, re.MULTILINE)
    return json.loads(match.group(1)) if match else {}


def plan(user: str) -> dict:
    question = user.rsplit("QUESTION:", 1)[-1].lower()
    if "forecast" in question or "bashorat" in question:
        return {"status": "unsupported", "message": "Forecasting is not supported.", "steps": [],
                "objective": "", "assumptions": []}  # fmt: skip
    columns = data_block(user, "dataset").get("columns", [])
    text = next((c for c in columns if c["type"] == "text"), None)
    number = next((c for c in columns if c["type"] in ("number", "integer", "decimal")), None)
    if text and number and "count" not in question:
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


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        name = body["text"]["format"]["name"]
        user = next(m["content"] for m in body["input"] if m["role"] == "user")
        out = plan(user) if name == "analysis_plan" else explain(user)
        reply = {
            "id": "resp_fake", "status": "completed", "model": body["model"],
            "output": [{"type": "message",
                        "content": [{"type": "output_text", "text": json.dumps(out)}]}],
            "usage": {"input_tokens": len(user) // 4, "output_tokens": 50},
        }  # fmt: skip
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9911
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
