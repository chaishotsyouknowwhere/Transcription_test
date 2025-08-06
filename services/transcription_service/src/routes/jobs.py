from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks, Depends
from fastapi.security import HTTPAuthorizationCredentials
import csv, io, uuid, logging, sys
from pathlib import Path

backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.auth.auth_service import auth_service, security
from shared.database.mongo_service import MongoService
from ..workers.celery_app import celery_app

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/bulk-process-youtube")

def current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return auth_service.get_current_user(credentials)

@router.post("/")
async def bulk_process(
    csv_file: UploadFile = File(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    user = auth_service.get_current_user(credentials)
    job_id = str(uuid.uuid4())

    try:
        # read CSV
        csv_bytes = await csv_file.read()
        urls = [row[0].strip() for row in csv.reader(io.StringIO(csv_bytes.decode())) if row]
        if not urls:
            raise HTTPException(status_code=400, detail="CSV is empty")

        MongoService().create_job(job_id, urls, {
            "language": language,
            "translation": enable_translation,
            "transliteration": enable_transliteration,
            "show_name": show_name
        })

        # enqueue tasks
        for idx, url in enumerate(urls, start=1):
            celery_app.send_task(
                "bulk_processor.process_url",
                args=[job_id, url, language, enable_translation,
                      enable_transliteration, show_name, idx]
            )

        return {"job_id": job_id, "total": len(urls)}
    except Exception as e:
        logger.error("Bulk setup failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))

