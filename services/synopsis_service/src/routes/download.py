from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.responses import FileResponse
from pathlib import Path
import sys

backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.auth.auth_service import auth_service, security

router = APIRouter(prefix="/download-synopsis")

def current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return auth_service.get_current_user(credentials)

@router.get("/{file_name}")
async def get_synopsis(file_name: str, credentials: HTTPAuthorizationCredentials = Depends(security)):
    auth_service.get_current_user(credentials)

    path = Path("backend/shared/generated_srts") / file_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="file not found")

    return FileResponse(path, filename=file_name, media_type="text/plain")

