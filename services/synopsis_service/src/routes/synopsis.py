from fastapi import APIRouter, HTTPException, Depends, Form
from fastapi.responses import JSONResponse
import uuid
import logging
import sys
from pathlib import Path
from typing import List, Dict

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from ..services.synopsis_generator import SynopsisService
from shared.auth.middleware import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

synopsis_service = SynopsisService()

@router.post("/generate-episode/")
async def generate_episode_synopsis(
    youtube_url: str = Form(...),
    episode_number: int = Form(...),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Generate synopsis for a single episode."""
    try:
        # Validate inputs
        if not show_name or not show_name.strip():
            raise HTTPException(status_code=400, detail="Show name is required")
        
        if episode_number < 1:
            raise HTTPException(status_code=400, detail="Episode number must be positive")
        
        session_id = str(uuid.uuid4())
        
        logger.info(f"Generating synopsis for {show_name} Episode {episode_number}")
        
        synopsis_text = await synopsis_service.generate_episode_synopsis(
            youtube_url, episode_number, show_name.strip(), session_id
        )
        
        return JSONResponse(content={
            "success": True,
            "synopsis": synopsis_text,
            "episode_number": episode_number,
            "show_name": show_name.strip(),
            "session_id": session_id
        })
        
    except Exception as e:
        logger.error(f"Error generating episode synopsis: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating synopsis: {str(e)}")

@router.post("/generate-show-summary/")
async def generate_show_summary(
    episode_synopses: List[Dict] = Form(...),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Generate overall show summary from episode synopses."""
    try:
        if not show_name or not show_name.strip():
            raise HTTPException(status_code=400, detail="Show name is required")
        
        if not episode_synopses:
            raise HTTPException(status_code=400, detail="Episode synopses are required")
        
        session_id = str(uuid.uuid4())
        
        logger.info(f"Generating show summary for {show_name}")
        
        summary_text = await synopsis_service.generate_show_summary(
            episode_synopses, show_name.strip(), session_id
        )
        
        return JSONResponse(content={
            "success": True,
            "summary": summary_text,
            "show_name": show_name.strip(),
            "episode_count": len(episode_synopses),
            "session_id": session_id
        })
        
    except Exception as e:
        logger.error(f"Error generating show summary: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating summary: {str(e)}")
