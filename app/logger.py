import json, os, sys, time, urllib.error, urllib.request

def log_event(stage: str, status: str, **fields) -> None:
    loki_url = os.getenv("LOKI_URL", "http://localhost:3100/loki/api/v1/push")
    record = {"stage": stage, "status": status, "timestamp": time.time(), **fields}
    print(json.dumps(record, ensure_ascii=False), flush=True)
    payload = {"streams": [{"stream": {"app": "fintech-payment-engine", "stage": stage}, "values": [[str(time.time_ns()), json.dumps(record, ensure_ascii=False)]]}]}
    try:
        req = urllib.request.Request(loki_url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=0.5):
            pass
    except (urllib.error.URLError, OSError) as exc:
        print(f"Loki push skipped: {exc}", file=sys.stderr, flush=True)
