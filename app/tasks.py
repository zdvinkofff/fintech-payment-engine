import json, os, redis
from app.celery_app import celery_app
from app.logger import log_event

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

def get_redis() -> redis.Redis:
    return redis.Redis.from_url(REDIS_URL, decode_responses=True)

@celery_app.task(bind=True, autoretry_for=(redis.ConnectionError,), retry_backoff=True, max_retries=3)
def process_payment(self, transaction_id: str) -> dict:
    r = get_redis()
    tx_raw = r.get(f"tx:{transaction_id}")
    if not tx_raw:
        return {"status": "NOT_FOUND"}
    tx = json.loads(tx_raw)
    account_id, target_id, amount, idem_key = tx["account_id"], tx["target_account_id"], int(tx["amount_cents"]), tx["idempotency_key"]
    with r.lock(f"lock:account:{account_id}", timeout=5, blocking_timeout=3):
        tx["status"] = "PROCESSING"
        r.set(f"tx:{transaction_id}", json.dumps(tx))
        log_event("CLEARING", "PROCESSING", transaction_id=transaction_id, idempotency_key=idem_key, account_id=account_id)
        if int(r.get(f"account:{account_id}:balance") or 0) < amount:
            tx["status"], tx["failure_reason"] = "FAILED_INSUFFICIENT_FUNDS", "Insufficient balance"
            r.set(f"tx:{transaction_id}", json.dumps(tx))
            log_event("CLEARING", "FAILED_INSUFFICIENT_FUNDS", transaction_id=transaction_id, idempotency_key=idem_key, account_id=account_id)
            return tx
        r.decrby(f"account:{account_id}:balance", amount)
        r.incrby(f"account:{target_id}:balance", amount)
        tx["status"], tx["failure_reason"] = "SETTLED", None
        r.set(f"tx:{transaction_id}", json.dumps(tx))
        log_event("SETTLEMENT", "SETTLED", transaction_id=transaction_id, idempotency_key=idem_key, account_id=account_id, amount_cents=amount)
        return tx
