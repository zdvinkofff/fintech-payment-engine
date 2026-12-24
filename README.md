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
## Ключевые инженерные решения

* **Строгая идемпотентность (`Idempotency-Key`):** входящие запросы `POST /api/v1/payments` фиксируются в Redis (`SET NX EX 86400`). При повторном запросе или сетевом ретрае шлюз мгновенно возвращает `200 OK` с флагом `duplicate: true` без повторного списания средств.
* **Распределённые блокировки (Distributed Locks):** воркеры Celery используют атомарные блокировки в Redis по идентификатору счёта, исключая состояние гонки (race condition) при параллельных операциях.
* **Приоритетная маршрутизация очередей:** разделение потока на `priority_queue` (мгновенные переводы) и `standard_queue` (фоновые начисления и сверки).
* **Сквозная наблюдаемость (Observability):** структурированные JSON-логи с `correlation_id` транзакции отправляются из FastAPI и Celery-воркеров в **Grafana Loki** для трассировки в **Grafana**.

## Быстрый запуск (Docker Compose)

1. Запустите инфраструктуру и сервисы:
```bash
git clone https://github.com
cd fintech-payment-engine
docker compose up --build -d
```

2. Доступные эндпоинты:
* **Swagger UI (документация API):** `http://localhost:8000/docs`
* **Grafana (логи и мониторинг):** `http://localhost:3000`

3. Запуск автотестов:
```bash
pytest -v
```
