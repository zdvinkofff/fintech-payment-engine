# FinTech Idempotent Transaction Engine

Высоконагруженный платёжный шлюз с защитой от двойных списаний, распределёнными блокировками и сквозным аудитом транзакций.

```mermaid
flowchart LR
    Client[API Client] -->|POST /api/v1/payments + Idempotency-Key| API[FastAPI :8000]
    API -->|SET NX EX 86400| Redis[(Redis 7: Idempotency & Locks)]
    API -->|Duplicate| Client200[200 OK: duplicate=true]
    API -->|202 Accepted| Celery[Celery: priority_queue / standard_queue]
    Celery --> Worker[Celery Worker]
    Worker <-->|Distributed Lock| Redis
    API -->|JSON Logs| Loki[Grafana Loki :3100]
    Worker -->|JSON Logs| Loki
    Loki --> Grafana[Grafana :3000]
```
