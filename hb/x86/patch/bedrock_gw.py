#!/usr/bin/env python3
"""Anthropic Messages API -> Amazon Bedrock InvokeModel gateway (host-only).

Used as the Harness-Bench "model service" so that every harness speaks the same
Anthropic Messages protocol to the per-trial ModelBudgetProxy, while AWS
credentials stay on the host (instance role, boto3 default chain).

  POST /v1/messages              (stream or not)
  POST /v1/messages/count_tokens (best effort, Bedrock CountTokens)
  GET  /v1/models

Every request appends one JSON line (no bodies, no credentials) to the usage log.
"""
from __future__ import annotations

import argparse
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

MODEL_ID = "jp.anthropic.claude-opus-5-5"
REGION = "ap-northeast-1"
BETA_DENY: set[str] = set()  # learned at runtime from Bedrock "Unexpected value(s)" errors
BETA_ALLOW_UNUSED = {
    "interleaved-thinking-2025-05-14",
    "fine-grained-tool-streaming-2025-05-14",
    "token-efficient-tools-2025-02-19",
    "context-management-2025-06-27",
}
DROP_KEYS = {"model", "stream", "metadata", "service_tier", "container", "mcp_servers"}
# Features of the first-party API that Bedrock rejects; harness clients may send them.
BETA_STRIP = {"mid-conversation-output-config-2026-07-01", "thinking-binding-controls-2026-08-01", "inline-tools-2026-09-15"}


def sanitize(out: dict) -> dict:
    """Fold mid-conversation system messages into the top-level system prompt and
    drop message-level keys Bedrock does not accept. Content is not changed."""
    msgs = out.get("messages")
    if isinstance(msgs, list):
        extra, kept = [], []
        for m in msgs:
            if not isinstance(m, dict):
                kept.append(m)
                continue
            if m.get("role") == "system":
                c = m.get("content")
                if isinstance(c, str):
                    extra.append({"type": "text", "text": c})
                elif isinstance(c, list):
                    extra += [b for b in c if isinstance(b, dict) and b.get("type") == "text"]
                continue
            kept.append({k: v for k, v in m.items() if k in ("role", "content")})
        out["messages"] = kept
        extra = [b for b in extra if b.get("text")]
        if extra:
            sys_ = out.get("system")
            if isinstance(sys_, str):
                sys_ = [{"type": "text", "text": sys_}] if sys_ else []
            elif not isinstance(sys_, list):
                sys_ = []
            out["system"] = sys_ + [{"type": "text", "text": b["text"]} for b in extra]
    th = out.get("thinking")
    if isinstance(th, dict):
        out["thinking"] = {k: v for k, v in th.items() if k in ("type", "budget_tokens", "display")}
    if out.get("temperature") == 1.0:
        out.pop("temperature")  # API default; Opus 5.5 rejects non-default values anyway
    return out

_lock = threading.Lock()
client = boto3.client(
    "bedrock-runtime",
    region_name=REGION,
    config=Config(read_timeout=600, connect_timeout=10, tcp_keepalive=True, max_pool_connections=64,
                  retries={"max_attempts": 4, "mode": "adaptive"}),
)
# Streams get a short read timeout: in the pilot a few requests got no bytes at all for 900 s.
# A stalled stream start is retried by botocore; a stall mid-stream becomes an error event.
stream_client = boto3.client(
    "bedrock-runtime",
    region_name=REGION,
    config=Config(read_timeout=120, connect_timeout=10, tcp_keepalive=True, max_pool_connections=64,
                  retries={"max_attempts": 4, "mode": "adaptive"}),
)
USAGE_LOG = None
import os
DUMP_DIR = os.environ.get("HB_GW_DUMP")


def log(rec: dict) -> None:
    with _lock:
        with open(USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def to_bedrock(body: dict, headers) -> dict:
    out = {k: v for k, v in body.items() if k not in DROP_KEYS}
    out["anthropic_version"] = "bedrock-2023-05-31"
    sanitize(out)
    betas = []
    for h in (headers.get_all("anthropic-beta") or []):
        betas += [b.strip() for b in h.split(",") if b.strip()]
    betas += [b for b in (body.get("anthropic_beta") or []) if isinstance(b, str)]
    betas = sorted({b for b in betas if b not in BETA_DENY and b not in BETA_STRIP})
    if betas:
        out["anthropic_beta"] = betas
    else:
        out.pop("anthropic_beta", None)
    return out


def call(fn, bb: str, rec: dict):
    """Invoke; if Bedrock rejects a beta name, drop it (remember it) and retry."""
    for _ in range(6):
        try:
            return fn(modelId=MODEL_ID, body=bb, contentType="application/json", accept="application/json")
        except ClientError as e:
            m = re.search(r"Unexpected value\(s\) `([^`]+)` for the `anthropic-beta", str(e))
            if not m:
                raise
            bad = {x.strip() for x in m.group(1).split(",")}
            with _lock:
                BETA_DENY.update(bad)
            d = json.loads(bb)
            d["anthropic_beta"] = [x for x in d.get("anthropic_beta", []) if x not in bad]
            if not d["anthropic_beta"]:
                d.pop("anthropic_beta")
            rec.setdefault("dropped_betas", []).extend(sorted(bad))
            bb = json.dumps(d)
    raise RuntimeError("too many beta retries")


def err_status(e: ClientError) -> tuple[int, str]:
    code = e.response.get("Error", {}).get("Code", "")
    if code in ("ThrottlingException", "ServiceQuotaExceededException", "TooManyRequestsException"):
        return 429, "rate_limit_error"
    if code in ("ValidationException",):
        return 400, "invalid_request_error"
    if code in ("ModelTimeoutException",):
        return 504, "timeout_error"
    if code in ("ServiceUnavailableException", "ModelNotReadyException"):
        return 529, "overloaded_error"
    if code in ("AccessDeniedException",):
        return 403, "permission_error"
    return 500, "api_error"


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_a):
        return

    def _json(self, status: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        if self.path.split("?")[0].rstrip("/") in ("/v1/models", "/models"):
            return self._json(200, {"data": [{"id": "claude-opus-5-5", "type": "model", "display_name": "Claude Opus 5.5 (Bedrock)"}], "has_more": False})
        self._json(404, {"type": "error", "error": {"type": "not_found_error", "message": self.path}})

    def do_POST(self):  # noqa: N802
        path = self.path.split("?")[0].rstrip("/")
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception as e:  # noqa: BLE001
            return self._json(400, {"type": "error", "error": {"type": "invalid_request_error", "message": f"bad json: {e}"}})
        if path.endswith("/messages/count_tokens"):
            try:
                b = to_bedrock(body, self.headers)
                b.setdefault("max_tokens", 1)
                r = client.count_tokens(modelId=MODEL_ID, input={"invokeModel": {"body": json.dumps(b)}})
                return self._json(200, {"input_tokens": r.get("inputTokens", 0)})
            except Exception as e:  # noqa: BLE001
                return self._json(404, {"type": "error", "error": {"type": "not_found_error", "message": f"count_tokens unavailable: {type(e).__name__}"}})
        if not path.endswith("/messages"):
            return self._json(404, {"type": "error", "error": {"type": "not_found_error", "message": self.path}})
        stream = bool(body.get("stream"))
        req_model = body.get("model")
        bb = json.dumps(to_bedrock(body, self.headers))
        if DUMP_DIR:
            with open(f"{DUMP_DIR}/last-request.json", "w") as f:
                f.write(json.dumps({"headers": {k: v for k, v in self.headers.items() if k.lower() not in ("authorization", "x-api-key")}, "body_in": body, "body_out": json.loads(bb)}, indent=1))
        t0 = time.time()
        rec = {"t": round(t0, 3), "stream": stream, "requested_model": req_model, "bedrock_model": MODEL_ID}
        try:
            if not stream:
                r = call(client.invoke_model, bb, rec)
                out = json.loads(r["body"].read())
                rec.update(served_model=out.get("model"), usage=out.get("usage"), status=200, stop=out.get("stop_reason"))
                out.setdefault("model", req_model or "claude-opus-5-5")
                self._json(200, out)
            else:
                r = call(stream_client.invoke_model_with_response_stream, bb, rec)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                usage = {}
                try:
                    events = iter(r["body"])
                except Exception:  # noqa: BLE001
                    raise
                while True:
                    try:
                        ev = next(events)
                    except StopIteration:
                        break
                    except Exception as e:  # noqa: BLE001  (read timeout mid-stream)
                        self.wfile.write(f"event: error\ndata: {json.dumps({'type': 'error', 'error': {'type': 'overloaded_error', 'message': 'upstream stream stalled: ' + type(e).__name__}})}\n\n".encode())
                        self.wfile.flush()
                        rec["stream_error"] = type(e).__name__
                        break
                    if "chunk" in ev:
                        d = json.loads(ev["chunk"]["bytes"])
                        d.pop("amazon-bedrock-invocationMetrics", None)
                        typ = d.get("type", "")
                        if typ == "message_start":
                            m = d.get("message", {})
                            rec["served_model"] = m.get("model")
                            usage.update(m.get("usage") or {})
                        elif typ == "message_delta":
                            usage.update(d.get("usage") or {})
                            rec["stop"] = (d.get("delta") or {}).get("stop_reason")
                        self.wfile.write(f"event: {typ}\ndata: {json.dumps(d)}\n\n".encode())
                        self.wfile.flush()
                    else:  # modeled stream exception
                        k = next(iter(ev))
                        msg = (ev[k] or {}).get("message", k)
                        self.wfile.write(f"event: error\ndata: {json.dumps({'type': 'error', 'error': {'type': 'overloaded_error' if 'hrottl' in k else 'api_error', 'message': msg}})}\n\n".encode())
                        self.wfile.flush()
                        rec["stream_error"] = k
                        break
                rec.update(usage=usage, status=200)
        except ClientError as e:
            st, typ = err_status(e)
            rec.update(status=st, error=e.response.get("Error", {}).get("Code"), message=str(e)[:300])
            try:
                self._json(st, {"type": "error", "error": {"type": typ, "message": str(e)}})
            except Exception:  # noqa: BLE001
                pass
        except (BrokenPipeError, ConnectionResetError) as e:
            rec.update(status=499, error=type(e).__name__)
        except Exception as e:  # noqa: BLE001
            rec.update(status=500, error=type(e).__name__, message=str(e)[:300])
            try:
                self._json(500, {"type": "error", "error": {"type": "api_error", "message": str(e)}})
            except Exception:  # noqa: BLE001
                pass
        finally:
            rec["sec"] = round(time.time() - t0, 2)
            log(rec)


def main():
    global USAGE_LOG
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18870)
    ap.add_argument("--usage-log", required=True)
    a = ap.parse_args()
    USAGE_LOG = a.usage_log
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    srv.request_queue_size = 64
    srv.daemon_threads = True
    print(f"bedrock gateway on 127.0.0.1:{a.port} -> {MODEL_ID}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
