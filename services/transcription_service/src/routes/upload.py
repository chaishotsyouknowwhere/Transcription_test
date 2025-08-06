from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File
from fastapi.responses import JSONResponse
import uuid
import logging
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from ..services.gemini_service import GeminiTranscriptionService
from ..services.file_handler import FileHandler
from shared.auth.middleware import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

transcription_service = GeminiTranscriptionService()
file_handler = FileHandler()

@router.post("/upload-video/")
async def upload_video(
    file: UploadFile = File(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Upload MP4 video file and generate SRT subtitle files."""
    try:
        # Validate mandatory show name
        if not show_name or not show_name.strip():
            raise HTTPException(status_code=400, detail="Show name is required and cannot be empty")
        
        show_name = show_name.strip()
        
        # Validate file type
        if not file.filename.lower().endswith('.mp4'):
            raise HTTPException(status_code=400, detail="Only MP4 files are supported")
        
        # Generate unique session ID
        session_id = str(uuid.uuid4())
        
        logger.info(f"Starting video processing for session {session_id}")
        logger.info(f"File: {file.filename}, Language: {language}, Show: {show_name}")
        logger.info(f"Translation: {enable_translation}, Transliteration: {enable_transliteration}")
        
        # Save uploaded file temporarily
        temp_video_path = await file_handler.save_uploaded_file(file, session_id)
        
        try:
            # Get video info for cost estimation
            video_info = await transcription_service.get_video_info(temp_video_path)
            duration_minutes = video_info.get("duration", 0) / 60
            
            # Calculate cost (base + translation + transliteration)
            base_cost = transcription_service.estimate_cost(duration_minutes)
            total_cost = base_cost
            if enable_translation:
                total_cost += base_cost * 0.3  # Translation adds ~30% cost
            if enable_transliteration:
                total_cost += base_cost * 0.3  # Transliteration adds ~30% cost
            
            logger.info(f"Video duration: {duration_minutes:.1f} minutes")
            logger.info(f"Estimated total cost: ${total_cost:.2f}")
            
            # Process video with Gemini (with episode number 1 for single video)
            logger.info(f"Processing video with Gemini for session {session_id}")
            srt_results = await transcription_service.transcribe_video_to_srt(
                temp_video_path, session_id, language, enable_translation, enable_transliteration, show_name, 1
            )
            
            # Clean up temporary video file
            await file_handler.cleanup_temp_files(temp_video_path)
            
            logger.info(f"Processing completed for session {session_id}")
            
            # Check if we got at least the original transcription
            if not srt_results or 'original' not in srt_results:
                raise Exception("Failed to generate original transcription")
            
            # Prepare download URLs
            download_urls = {}
            for srt_type, srt_path in srt_results.items():
                download_urls[srt_type] = f"/download-srt/{session_id}/{srt_type}"
            
            # Prepare success message
            success_message = "Transcription completed successfully"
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
                    "duration_minutes": round(duration_minutes, 1),
                    "estimated_cost": round(total_cost, 2),
                    "features_used": {
                        "original": True,
                        "translation": enable_translation and 'translated' in srt_results,
                        "transliteration": enable_transliteration and 'transliterated' in srt_results
                    }
                }
            })
            
        except Exception as e:
            # Clean up on error
            await file_handler.cleanup_temp_files(temp_video_path)
            raise e
            
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error processing video: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing video: {str(e)}")
