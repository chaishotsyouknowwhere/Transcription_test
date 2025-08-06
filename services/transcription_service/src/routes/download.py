from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials
from pathlib import Path
import shutil, logging, tempfile, sys

backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.auth.auth_service import auth_service, security
from shared.config.settings import Config
from shared.database.mongo_service import MongoService

router = APIRouter(prefix="/download-subtitle-zip")
logger = logging.getLogger(__name__)

def current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return auth_service.get_current_user(credentials)

@router.get("/{job_id}")
async def download_zip(job_id: str, credentials: HTTPAuthorizationCredentials = Depends(security)):
    auth_service.get_current_user(credentials)

    results = MongoService().get_job_results(job_id)
    if "error" in results:
        raise HTTPException(status_code=404, detail=results["error"])

    # collect file paths
    files = []
    for task in results["results"]:
        for fpath in task.get("download_urls", {}).values():
            if Path(fpath).exists():
                files.append(fpath)

    if not files:
        raise HTTPException(status_code=404, detail="No files for this job")

    # create zip
    tmp_dir = tempfile.mkdtemp()
    zip_path = Path(tmp_dir) / f"{job_id}.zip"
    shutil.make_archive(str(zip_path.with_suffix('')), 'zip', Config.OUTPUT_DIR)

    return FileResponse(zip_path.with_suffix('.zip'), filename=f"{job_id}.zip")

