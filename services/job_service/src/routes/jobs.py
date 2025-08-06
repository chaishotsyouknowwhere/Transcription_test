from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
import uuid
import time
import logging
import pandas as pd
import io
import re
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from ..workers.celery_worker import process_bulk_videos_task, process_bulk_synopsis_task
from shared.database.mongo_service import MongoService
from shared.auth.middleware import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

mongo_service = MongoService()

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

@router.post("/bulk-process-youtube/")
async def bulk_process_youtube(
    csv_file: UploadFile = File(...),
    language: str = Form(default="auto"),
    enable_translation: bool = Form(default=False),
    enable_transliteration: bool = Form(default=False),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Bulk process YouTube URLs from CSV file using Celery for async processing."""
    try:
        # Validate mandatory show name
        if not show_name or not show_name.strip():
            raise HTTPException(status_code=400, detail="Show name is required and cannot be empty")
        
        show_name = show_name.strip()
        
        # Validate file type
        if not csv_file.filename.lower().endswith('.csv'):
            raise HTTPException(status_code=400, detail="Only CSV files are supported")
        
        # Read CSV content
        csv_content = await csv_file.read()
        csv_data = pd.read_csv(io.StringIO(csv_content.decode('utf-8')))
        
        # Validate CSV structure
        if 'url' not in csv_data.columns:
            raise HTTPException(status_code=400, detail="CSV must contain a 'url' column")
        
        # Filter valid YouTube URLs
        urls = []
        for idx, row in csv_data.iterrows():
            url = str(row['url']).strip()
            if validate_youtube_url(url):
                urls.append(normalize_youtube_url(url))
            else:
                logger.warning(f"Skipping invalid URL in row {idx}: {url}")
        
        if not urls:
            raise HTTPException(status_code=400, detail="No valid YouTube URLs found in CSV")
        
        # Limit to 20 URLs
        if len(urls) > 20:
            raise HTTPException(status_code=400, detail="Maximum 20 URLs allowed for bulk processing")
        
        # Check for too many active jobs (CPU protection)
        active_jobs = mongo_service.get_active_jobs_count()
        if active_jobs >= 3:  # Limit concurrent bulk jobs
            raise HTTPException(
                status_code=429, 
                detail="Too many active bulk jobs. Please wait for current jobs to complete before starting new ones."
            )
        
        logger.info(f"Starting bulk processing of {len(urls)} YouTube URLs for show: {show_name}")
        
        # Generate unique job ID
        job_id = f"bulk_{int(time.time())}_{str(uuid.uuid4())[:8]}"
        
        # Prepare processing options
        options = {
            'language': language,
            'enable_translation': enable_translation,
            'enable_transliteration': enable_transliteration,
            'show_name': show_name
        }
        
        # Create job record in MongoDB
        mongo_service.create_job(job_id, urls, options)
        
        # Start bulk processing task asynchronously
        process_bulk_videos_task.delay(job_id, urls, options)
        
        return JSONResponse(content={
            "success": True,
            "message": f"Bulk processing started for {len(urls)} URLs",
            "job_id": job_id,
            "show_name": show_name,
            "total_urls": len(urls),
            "status_endpoint": f"/bulk-status/{job_id}",
            "estimated_completion_time": f"{len(urls) * 2} minutes"  # Rough estimate
        })
        
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error in bulk processing setup: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error setting up bulk processing: {str(e)}")

@router.post("/bulk-process-synopsis/")
async def bulk_process_synopsis(
    csv_file: UploadFile = File(...),
    show_name: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Bulk process YouTube URLs for synopsis generation using Celery for async processing."""
    try:
        # Validate mandatory show name
        if not show_name or not show_name.strip():
            raise HTTPException(status_code=400, detail="Show name is required and cannot be empty")
        
        show_name = show_name.strip()
        
        # Validate file type
        if not csv_file.filename.lower().endswith('.csv'):
            raise HTTPException(status_code=400, detail="Only CSV files are supported")
        
        # Read CSV content
        csv_content = await csv_file.read()
        csv_data = pd.read_csv(io.StringIO(csv_content.decode('utf-8')))
        
        # Validate CSV structure
        if 'url' not in csv_data.columns:
            raise HTTPException(status_code=400, detail="CSV must contain a 'url' column")
        
        # Filter valid YouTube URLs
        urls = []
        for idx, row in csv_data.iterrows():
            url = str(row['url']).strip()
            if validate_youtube_url(url):
                urls.append(normalize_youtube_url(url))
            else:
                logger.warning(f"Skipping invalid URL in row {idx}: {url}")
        
        if not urls:
            raise HTTPException(status_code=400, detail="No valid YouTube URLs found in CSV")
        
        # Limit to 20 URLs
        if len(urls) > 20:
            raise HTTPException(status_code=400, detail="Maximum 20 URLs allowed for bulk synopsis processing")
        
        # Check for too many active jobs (CPU protection)
        active_jobs = mongo_service.get_active_jobs_count()
        if active_jobs >= 3:  # Limit concurrent bulk jobs
            raise HTTPException(
                status_code=429, 
                detail="Too many active bulk jobs. Please wait for current jobs to complete before starting new ones."
            )
        
        logger.info(f"Starting bulk synopsis processing of {len(urls)} YouTube URLs for show: {show_name}")
        
        # Generate unique job ID
        job_id = f"synopsis_{int(time.time())}_{str(uuid.uuid4())[:8]}"
        
        # Prepare processing options
        options = {
            'show_name': show_name,
            'job_type': 'synopsis'
        }
        
        # Create job record in MongoDB
        mongo_service.create_job(job_id, urls, options)
        
        # Start bulk synopsis processing task asynchronously
        process_bulk_synopsis_task.delay(job_id, urls, options)
        
        return JSONResponse(content={
            "success": True,
            "message": f"Bulk synopsis processing started for {len(urls)} URLs",
            "job_id": job_id,
            "show_name": show_name,
            "total_urls": len(urls),
            "status_endpoint": f"/bulk-status/{job_id}",
            "estimated_completion_time": f"{len(urls) * 1} minutes"  # Synopsis is faster
        })
        
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error in bulk synopsis setup: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error setting up bulk synopsis processing: {str(e)}")
