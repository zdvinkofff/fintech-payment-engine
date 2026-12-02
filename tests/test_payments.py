from concurrent.futures import ThreadPoolExecutor
import allure, pytest, redis
from fastapi.testclient import TestClient
from app.celery_app import celery_app
from app.main import app

@pytest.fixture(autouse=True)
def setup_redis_and_celery():
    celery_app.conf.task_always_eager = True
    r = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
    r.flushdb()
    r.set("account:acc_1001:balance", 100000)
    r.set("account:acc_2002:balance", 0)
    yield r
    r.flushdb()

client = TestClient(app)

@allure.feature("Payments Engine")
def test_payment_flow_and_idempotency():
    payload = {"account_id": "acc_1001", "target_account_id": "acc_2002", "amount_cents": 15000, "currency": "RUB", "priority": "high"}
    headers = {"Idempotency-Key": "idem-storm-9999"}
    with ThreadPoolExecutor(max_workers=20) as pool:
        responses = list(pool.map(lambda _: client.post("/api/v1/payments", json=payload, headers=headers), range(20)))
    codes = [r.status_code for r in responses]
    assert codes.count(202) == 1 and codes.count(200) == 19
    assert client.get("/api/v1/accounts/acc_1001").json()["balance_cents"] == 85000
