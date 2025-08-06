from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from pathlib import Path
import logging
import sys
import os
import zipfile
import tempfile

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from ..services.file_manager import FileManager
from shared.auth.middleware import get_current_user
from shared.database.mongo_service import MongoService

logger = logging.getLogger(__name__)
router = APIRouter()

file_manager = FileManager()
mongo_service = MongoService()

@router.get("/download-srt/{session_id}/{srt_type}")
async def download_srt(session_id: str, srt_type: str, current_user: dict = Depends(get_current_user)):
    """Download the generated SRT file of specified type with clean naming convention."""
    try:
        # Parse session_id to extract show name and episode number
        # Format: show_name_episode_number
        parts = session_id.split('_')
        
        if len(parts) >= 2:
            show_name = parts[0]
            episode_number = parts[1]
        else:
            # Fallback for legacy format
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
        
        # Generate file name: show_name_episode_suffix.srt
        suffix = type_suffix_map[srt_type]
        srt_filename = f"{show_name}_{episode_number}_{suffix}.srt"
        srt_path = file_manager.get_srt_file_path(srt_filename)
        
        if not srt_path or not srt_path.exists():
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

@router.get("/download-subtitle-zip/{job_id}")
async def download_subtitle_zip(job_id: str, current_user: dict = Depends(get_current_user)):
    """Download all subtitle files from a bulk job as a zip file."""
    try:
        # Get job status and results
        job_status = mongo_service.get_job_status(job_id)
        if not job_status:
            raise HTTPException(status_code=404, detail="Job not found")
        
        if job_status.get('status') != 'completed':
            raise HTTPException(status_code=400, detail="Job is not completed yet")
        
        # Get job results to find all successful files
        results = mongo_service.get_job_results(job_id)
        if 'error' in results:
            raise HTTPException(status_code=500, detail=results['error'])
        
        successful_results = [r for r in results.get('results', []) if r.get('success', False)]
        if not successful_results:
            raise HTTPException(status_code=404, detail="No successful subtitle files found")
        
        # Create zip file
        show_name = job_status.get('options', {}).get('show_name', 'subtitles')
        zip_filename = f"{show_name}_all_subtitles.zip"
        
        # Create temporary zip file
        temp_zip = tempfile.NamedTemporaryFile(delete=False, suffix='.zip')
        temp_zip_path = temp_zip.name
        temp_zip.close()
        
        try:
            with zipfile.ZipFile(temp_zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                files_added = 0
                
                for result in successful_results:
                    episode_number = result.get('episode_number', 1)
                    generated_files = result.get('generated_files', [])
                    
                    # Map SRT types to file suffixes
                    type_suffix_map = {
                        "original": "telugu",
                        "translated": "english", 
                        "transliterated": "tinglish"
                    }
                    
                    # Add each generated file type to zip
                    for file_type in generated_files:
                        if file_type in type_suffix_map:
                            suffix = type_suffix_map[file_type]
                            srt_filename = f"{show_name}_{episode_number}_{suffix}.srt"
                            srt_path = file_manager.get_srt_file_path(srt_filename)
                            
                            if srt_path and srt_path.exists():
                                # Add file to zip with a clear name
                                arcname = f"Episode_{episode_number:02d}_{suffix}.srt"
                                zipf.write(srt_path, arcname)
                                files_added += 1
                                logger.info(f"Added {srt_filename} to zip as {arcname}")
                
                if files_added == 0:
                    raise HTTPException(status_code=404, detail="No subtitle files found to zip")
                
                logger.info(f"Created zip file with {files_added} subtitle files")
            
            # Return the zip file
            return FileResponse(
                path=temp_zip_path,
                filename=zip_filename,
                media_type="application/zip",
                background=lambda: os.unlink(temp_zip_path)  # Clean up temp file after sending
            )
            
        except Exception as e:
            # Clean up temp file on error
            if os.path.exists(temp_zip_path):
                os.unlink(temp_zip_path)
            raise e
        
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error creating subtitle zip: {str(e)}")
        raise HTTPException(status_code=500, detail="Error creating subtitle zip file")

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
