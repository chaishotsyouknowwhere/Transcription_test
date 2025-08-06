from .celery_app import celery_app
import uuid, logging, sys
from pathlib import Path

backend_path = Path(__file__).parent.parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.database.mongo_service import MongoService
from ..services import gemini_service

logger = logging.getLogger(__name__)

@celery_app.task(name="bulk_processor.process_url")
def process_url(job_id: str, url: str, language: str,
                enable_translation: bool, enable_transliteration: bool,
                show_name: str, episode_number: int):
    """Celery task: transcribe a single YouTube URL."""
    task_id = str(uuid.uuid4())
    mongo = MongoService()
    mongo.create_task(task_id, job_id, url, {
        "episode_number": episode_number
    })
    mongo.increment_job_progress(job_id, "processing")

    try:
        result = asyncio.run(
            gemini_service.process_youtube(
                url, task_id, language,
                enable_translation, enable_transliteration,
                show_name, episode_number
            )
        )
        mongo.update_task_status(task_id, "completed", {
            "session_id": task_id,
            "download_urls": result,
            "estimated_cost": 0,
            "episode_number": episode_number
        })
        mongo.increment_job_progress(job_id, "completed")
    except Exception as e:
        logger.error("Task failed: %s", e)
        mongo.update_task_status(task_id, "failed", {"error": str(e)})
        mongo.increment_job_progress(job_id, "failed")

