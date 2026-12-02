import json, os, time, uuid
from typing import Literal
import redis
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from app.logger import log_event
from app.tasks import process_payment

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
app = FastAPI(title="FinTech Idempotent Transaction Engine", version="1.0.0")

def get_redis() -> redis.Redis:
    return redis.Redis.from_url(REDIS_URL, decode_responses=True)

class PaymentCreateRequest(BaseModel):
    account_id: str = Field(..., min_length=3, max_length=64)
    target_account_id: str = Field(..., min_length=3, max_length=64)
    amount_cents: int = Field(..., gt=0)
    currency: Literal["RUB", "USD", "EUR"] = "RUB"
    priority: Literal["high", "normal"] = "normal"

    @model_validator(mode="after")
    def check_distinct_accounts(self):
        if self.account_id == self.target_account_id:
            raise ValueError("Source and target accounts must differ")
        return self

@app.post("/api/v1/payments")
def create_payment(payload: PaymentCreateRequest, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    if not idempotency_key or not (8 <= len(idempotency_key.strip()) <= 64):
        raise HTTPException(status_code=400, detail="Missing or invalid Idempotency-Key")
    idem_key, r = idempotency_key.strip(), get_redis()
    idem_redis_key, tx_id = f"idempotency:{idem_key}", f"tx_{uuid.uuid4().hex[:12]}"
    queue_name = "priority_queue" if payload.priority == "high" else "standard_queue"
    initial_response = {"transaction_id": tx_id, "idempotency_key": idem_key, "status": "QUEUED", "queue": queue_name, "duplicate": False}
    if not r.set(idem_redis_key, json.dumps(initial_response), nx=True, ex=86400):
        cached = json.loads(r.get(idem_redis_key))
        cached["duplicate"] = True
        log_event("INGEST", "DUPLICATE_BLOCKED", transaction_id=cached["transaction_id"], idempotency_key=idem_key, account_id=payload.account_id)
        return JSONResponse(status_code=200, content=cached)
    tx_record = {"transaction_id": tx_id, "idempotency_key": idem_key, "account_id": payload.account_id, "target_account_id": payload.target_account_id, "amount_cents": payload.amount_cents, "currency": payload.currency, "priority": payload.priority, "status": "QUEUED", "failure_reason": None}
    r.set(f"tx:{tx_id}", json.dumps(tx_record))
    log_event("INGEST", "QUEUED", transaction_id=tx_id, idempotency_key=idem_key, account_id=payload.account_id, queue=queue_name)
    process_payment.apply_async(args=[tx_id], queue=queue_name)
    return JSONResponse(status_code=202, content=initial_response)

@app.get("/api/v1/payments/{transaction_id}")
def get_payment(transaction_id: str):
    raw = get_redis().get(f"tx:{transaction_id}")
    if not raw:
        raise HTTPException(status_code=404, detail="Transaction not found")
    data = json.loads(raw)
    return {"transaction_id": data["transaction_id"], "account_id": data["account_id"], "target_account_id": data["target_account_id"], "amount_cents": data["amount_cents"], "status": data["status"], "failure_reason": data.get("failure_reason")}

@app.get("/api/v1/accounts/{account_id}")
def get_account(account_id: str):
    bal = get_redis().get(f"account:{account_id}:balance")
    if bal is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"account_id": account_id, "balance_cents": int(bal), "currency": "RUB"}
