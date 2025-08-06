import os, sys
from celery import Celery
from pathlib import Path

backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.config.settings import Config

celery_app = Celery(
    "transcription_tasks",
    broker=Config.CELERY_BROKER_URL,
    backend=Config.CELERY_RESULT_BACKEND
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    worker_concurrency=Config.MAX_WORKER_CONCURRENCY
)

