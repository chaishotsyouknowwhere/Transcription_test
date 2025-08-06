from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File
import httpx
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from shared.auth.middleware import get_current_user

router = APIRouter()


# Service URLs
TRANSCRIPTION_SERVICE = "http://localhost:8001"
SYNOPSIS_SERVICE = "http://localhost:8002"
JOB_SERVICE = "http://localhost:8003"
FILE_SERVICE = "http://localhost:8004"


@router.post("/upload-video/")
async def upload_video(
    file: UploadFile = File(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Proxy video upload to transcription service."""
    async with httpx.AsyncClient(timeout=1800) as client:  # 30 min timeout
        try:
            # Forward to transcription service
            files = {"file": (file.filename, await file.read(), file.content_type)}
            data = {
                "language": language,
                "enable_translation": enable_translation,
                "enable_transliteration": enable_transliteration,
                "show_name": show_name
            }
            
            response = await client.post(
                f"{TRANSCRIPTION_SERVICE}/upload-video/",
                files=files,
                data=data,
                headers={"Authorization": f"Bearer {current_user.get('token', '')}"}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=response.text)
            
            return response.json()
            
        except httpx.TimeoutException:
            raise HTTPException(status_code=408, detail="Request timeout")
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@router.post("/process-youtube/")
async def process_youtube(
    youtube_url: str = Form(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Proxy YouTube processing to transcription service."""
    async with httpx.AsyncClient(timeout=1800) as client:
        try:
            data = {
                "youtube_url": youtube_url,
                "language": language,
                "enable_translation": enable_translation,
                "enable_transliteration": enable_transliteration,
                "show_name": show_name
            }
            
            response = await client.post(
                f"{TRANSCRIPTION_SERVICE}/youtube/process-youtube/",
                data=data,
                headers={"Authorization": f"Bearer {current_user.get('token', '')}"}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=response.text)
            
            return response.json()
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@router.post("/bulk-process-youtube/")
async def bulk_process_youtube(
    csv_file: UploadFile = File(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Proxy bulk processing to job service."""
    async with httpx.AsyncClient(timeout=60) as client:
        try:
            files = {"csv_file": (csv_file.filename, await csv_file.read(), csv_file.content_type)}
            data = {
                "language": language,
                "enable_translation": enable_translation,
                "enable_transliteration": enable_transliteration,
                "show_name": show_name
            }
            
            response = await client.post(
                f"{JOB_SERVICE}/bulk-process-youtube/",
                files=files,
                data=data,
                headers={"Authorization": f"Bearer {current_user.get('token', '')}"}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=response.text)
            
            return response.json()
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@router.get("/bulk-status/{job_id}")
async def get_bulk_status(job_id: str, current_user: dict = Depends(get_current_user)):
    """Proxy bulk status to job service."""
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            response = await client.get(
                f"{JOB_SERVICE}/bulk-status/{job_id}",
                headers={"Authorization": f"Bearer {current_user.get('token', '')}"}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=response.text)
            
            return response.json()
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@router.get("/download-srt/{session_id}/{srt_type}")
async def download_srt(session_id: str, srt_type: str, current_user: dict = Depends(get_current_user)):
    """Proxy file downloads to file service."""
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            response = await client.get(
                f"{FILE_SERVICE}/download-srt/{session_id}/{srt_type}",
                headers={"Authorization": f"Bearer {current_user.get('token', '')}"}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=response.text)
            
            # Stream the file response
            return response
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
