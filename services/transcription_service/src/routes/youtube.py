from fastapi import APIRouter, HTTPException, Depends, Form
from fastapi.responses import JSONResponse
import uuid
import logging
import re
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from ..services.gemini_service import GeminiTranscriptionService
from shared.auth.middleware import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

transcription_service = GeminiTranscriptionService()

def validate_youtube_url(url: str) -> bool:
    """Validate if URL is a valid YouTube URL."""
    youtube_patterns = [
        r'^https?://(www\.)?youtube\.com/watch\?v=[\w-]+',
        r'^https?://(www\.)?youtu\.be/[\w-]+',
        r'^https?://m\.youtube\.com/watch\?v=[\w-]+',
        r'^https?://youtube\.com/watch\?v=[\w-]+',
    ]
    
    for pattern in youtube_patterns:
        if re.match(pattern, url):
            return True
    return False

def normalize_youtube_url(url: str) -> str:
    """Normalize YouTube URL to standard format."""
    patterns = [
        r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/v/)([^&\n?#]+)',
        r'youtube\.com/watch\?.*v=([^&\n?#]+)'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            video_id = match.group(1)
            return f"https://www.youtube.com/watch?v={video_id}"
    
    return url

@router.post("/process-youtube/")
async def process_youtube(
    youtube_url: str = Form(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Process YouTube video URL and generate SRT subtitle files."""
    try:
        # Validate mandatory show name
        if not show_name or not show_name.strip():
            raise HTTPException(status_code=400, detail="Show name is required and cannot be empty")
        
        show_name = show_name.strip()
        
        # Validate YouTube URL
        if not validate_youtube_url(youtube_url):
            raise HTTPException(status_code=400, detail="Invalid YouTube URL. Please provide a valid YouTube video URL.")
        
        # Normalize URL
        normalized_url = normalize_youtube_url(youtube_url)
        
        # Generate unique session ID
        session_id = str(uuid.uuid4())
        
        logger.info(f"Starting YouTube processing for session {session_id}")
        logger.info(f"URL: {normalized_url}, Language: {language}, Show: {show_name}")
        logger.info(f"Translation: {enable_translation}, Transliteration: {enable_transliteration}")
        
        # Process YouTube URL with Gemini (with episode number 1 for single video)
        logger.info(f"Processing YouTube video with Gemini for session {session_id}")
        srt_results = await transcription_service.transcribe_youtube_to_srt(
            normalized_url, session_id, language, enable_translation, enable_transliteration, show_name, 1
        )
        
        logger.info(f"YouTube processing completed for session {session_id}")
        
        # Check if we got at least the original transcription
        if not srt_results or 'original' not in srt_results:
            raise Exception("Failed to generate original transcription")
        
        # Prepare download URLs
        download_urls = {}
        for srt_type, srt_path in srt_results.items():
            download_urls[srt_type] = f"/download-srt/{session_id}/{srt_type}"
        
        # Estimate cost (rough estimate since we don't have duration)
        estimated_cost = 2.0  # Base estimate for YouTube videos
        if enable_translation and 'translated' in srt_results:
            estimated_cost += estimated_cost * 0.3
        if enable_transliteration and 'transliterated' in srt_results:
            estimated_cost += estimated_cost * 0.3
        
        # Prepare success message
        success_message = "YouTube transcription completed successfully"
        if enable_translation and 'translated' not in srt_results:
            success_message += " (translation failed due to temporary API issues)"
        if enable_transliteration and 'transliterated' not in srt_results:
            success_message += " (transliteration failed due to temporary API issues)"
        
        return JSONResponse(content={
            "success": True,
            "message": success_message,
            "download_urls": download_urls,
            "session_id": session_id,
            "generated_files": list(srt_results.keys()),
            "video_info": {
                "source": "YouTube",
                "url": normalized_url,
                "estimated_cost": round(estimated_cost, 2),
                "features_used": {
                    "original": True,
                    "translation": enable_translation and 'translated' in srt_results,
                    "transliteration": enable_transliteration and 'transliterated' in srt_results
                }
            }
        })
        
    except HTTPException as e:
        raise e
    except Exception as e:
        error_message = str(e)
        logger.error(f"Error processing YouTube video: {error_message}")
        
        # Provide more helpful error messages
        if "YouTube URL processing not supported" in error_message or "Invalid or unsupported file uri" in error_message:
            raise HTTPException(
                status_code=400, 
                detail="YouTube URL processing is currently not supported due to API limitations. Please download the video as an MP4 file and upload it directly using the 'Video Upload' tab instead."
            )
        elif "timed out" in error_message.lower():
            raise HTTPException(
                status_code=408,
                detail="YouTube video processing timed out. This may happen with very long videos. Please try with a shorter video or download and upload the MP4 file directly."
            )
        else:
            raise HTTPException(status_code=500, detail=f"Error processing YouTube video: {error_message}")
