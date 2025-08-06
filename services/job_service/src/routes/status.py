from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse, FileResponse
from pathlib import Path
import sys
import logging

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from shared.database.mongo_service import MongoService
from shared.auth.middleware import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

mongo_service = MongoService()

@router.get("/bulk-status/{job_id}")
async def get_bulk_status(job_id: str, current_user: dict = Depends(get_current_user)):
    """Get status and progress of bulk processing job."""
    try:
        job_status = mongo_service.get_job_status(job_id)
        
        if not job_status:
            raise HTTPException(status_code=404, detail="Job not found")
        
        return JSONResponse(content={
            "success": True,
            "job": job_status
        })
        
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting bulk status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting job status: {str(e)}")

@router.get("/bulk-results/{job_id}")
async def get_bulk_results(job_id: str, current_user: dict = Depends(get_current_user)):
    """Get complete results of bulk processing job."""
    try:
        results = mongo_service.get_job_results(job_id)
        
        if 'error' in results:
            if results['error'] == 'Job not found':
                raise HTTPException(status_code=404, detail="Job not found")
            else:
                raise HTTPException(status_code=500, detail=results['error'])
        
        return JSONResponse(content={
            "success": True,
            **results
        })
        
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting bulk results: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting job results: {str(e)}")

@router.get("/download-synopsis-zip/{job_id}")
async def download_synopsis_zip(job_id: str, current_user: dict = Depends(get_current_user)):
    """Download the synopsis zip file for a completed synopsis job."""
    try:
        # Get job status
        job_status = mongo_service.get_job_status(job_id)
        
        if not job_status:
            raise HTTPException(status_code=404, detail="Job not found")
        
        if job_status.get('status') != 'completed':
            raise HTTPException(status_code=400, detail="Job is not completed yet")
        
        # Get zip file path
        zip_file_path = job_status.get('zip_file_path')
        if not zip_file_path or not Path(zip_file_path).exists():
            raise HTTPException(status_code=404, detail="Synopsis zip file not found")
        
        show_name = job_status.get('options', {}).get('show_name', 'show')
        filename = f"{show_name}_synopsis_collection.zip"
        
        return FileResponse(
            path=zip_file_path,
            filename=filename,
            media_type="application/zip"
        )
        
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error downloading synopsis zip: {str(e)}")
        raise HTTPException(status_code=500, detail="Error downloading synopsis zip file")
