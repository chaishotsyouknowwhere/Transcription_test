from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials
from pathlib import Path
import logging
import sys

# Add backend to path for imports
backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.auth.auth_service import auth_service, security
from shared.config.settings import Config

logger = logging.getLogger(__name__)
download_router = APIRouter()

# Authentication dependency
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return auth_service.get_current_user(credentials)

@download_router.get("/download-srt/{session_id}/{srt_type}")
async def download_srt(session_id: str, srt_type: str, current_user: dict = Depends(get_current_user)):
    """
    Download the generated SRT file of specified type for video uploads.
    
    Args:
        session_id: Session identifier
        srt_type: Type of SRT file (original, translated, transliterated)
    
    Returns:
        FileResponse with SRT file
    """
    try:
        # Parse session_id to extract show name and episode number
        parts = session_id.split('_')
        
        if len(parts) >= 2:
            show_name = parts[0]
            episode_number = parts[1]
        else:
            # Fallback for UUID format
            show_name = "video"
            episode_number = "1"
        
        # Map SRT types to file suffixes
        type_suffix_map = {
            "original": "telugu",
            "translated": "english", 
            "transliterated": "tinglish"
        }
        
        if srt_type not in type_suffix_map:
            raise HTTPException(status_code=400, detail="Invalid SRT type. Must be: original, translated, or transliterated")
        
        # Generate file name
        suffix = type_suffix_map[srt_type]
        srt_filename = f"{show_name}_{episode_number}_{suffix}.srt"
        srt_path = Path(Config.OUTPUT_DIR) / srt_filename
        
        if not srt_path.exists():
            raise HTTPException(status_code=404, detail=f"SRT file not found: {srt_filename}")
        
        return FileResponse(
            path=srt_path,
            filename=srt_filename,
            media_type="application/x-subrip"
        )
        
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error downloading SRT file: {str(e)}")
        raise HTTPException(status_code=500, detail="Error downloading SRT file")

