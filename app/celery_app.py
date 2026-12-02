import os
from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
celery_app = Celery("fintech_payments", broker=REDIS_URL, backend=REDIS_URL, include=["app.tasks"])
celery_app.conf.update(task_default_queue="standard_queue", task_routes={"app.tasks.process_payment": {"queue": "standard_queue"}}, task_serializer="json", result_serializer="json", accept_content=["json"])
