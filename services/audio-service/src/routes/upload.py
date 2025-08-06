from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
import logging
import uuid
import sys
from pathlib import Path
import httpx

# Add backend to path for imports
backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.auth.auth_service import auth_service, security
from shared.config.settings import Config
from shared.utils.file_utils import FileUtils
from ..services.video_processor import VideoProcessor

logger = logging.getLogger(__name__)
upload_router = APIRouter()

# Initialize services
file_utils = FileUtils()
video_processor = VideoProcessor()

# Authentication dependency
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return auth_service.get_current_user(credentials)

@upload_router.post("/upload-video/")
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload MP4 video file and process with Gemini AI.
    
    Args:
        file: MP4 video file
        language: Language code for transcription
        enable_translation: Generate English translation
        enable_transliteration: Generate transliterated version
        show_name: Show name for the video (mandatory)
    
    Returns:
        JSON response with processing results
    """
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
        temp_video_path = await file_utils.save_uploaded_file(file, session_id)
        
        try:
            # Validate file size
            if not file_utils.validate_file_size(temp_video_path):
                raise HTTPException(status_code=400, detail="File size exceeds maximum limit")
            
            # Process video with transcription service
            processing_data = {
                "video_path": temp_video_path,
                "session_id": session_id,
                "language": language,
                "enable_translation": enable_translation,
                "enable_transliteration": enable_transliteration,
                "show_name": show_name,
                "episode_number": 1
            }
            
            # Call transcription service
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(
                    f"{Config.TRANSCRIPTION_SERVICE_URL}/process-video/",
                    json=processing_data,
                    headers={"Authorization": f"Bearer {auth_service.create_access_token({'sub': current_user['username']})}"} 
                )
                
                if response.status_code != 200:
                    raise HTTPException(status_code=response.status_code, detail=response.text)
                
                result = response.json()
            
            # Schedule cleanup of temporary files
            background_tasks.add_task(file_utils.cleanup_temp_files, temp_video_path)
            
            logger.info(f"Processing completed for session {session_id}")
            
            return JSONResponse(content=result)
            
        except Exception as e:
            # Clean up on error
            await file_utils.cleanup_temp_files(temp_video_path)
            raise e
            
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error processing video: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing video: {str(e)}")

