from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPAuthorizationCredentials
import logging
import sys
from pathlib import Path

backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.auth.auth_service import auth_service, security
from ..services import gemini_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/process-video")

def current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return auth_service.get_current_user(credentials)

@router.post("/")
async def process_video(payload: dict, credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    Payload comes from Audio-Service after file upload.
    """
    user = auth_service.get_current_user(credentials)
    session_id = payload["session_id"]
    try:
        output = await gemini_service.process_single_video(
            payload["video_path"],
            session_id,
            payload["language"],
            payload["enable_translation"],
            payload["enable_transliteration"],
            payload["show_name"],
            payload["episode_number"]
        )
        return {"session_id": session_id, "files": output}
    except Exception as e:
        logger.error("Video processing failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
