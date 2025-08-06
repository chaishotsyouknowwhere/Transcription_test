# This is your complete celery_app.py content with modified imports for microservices

from celery import Celery
import os
import logging
from typing import Dict, List
import asyncio
import sys
from pathlib import Path
import time
import zipfile

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from shared.database.mongo_service import MongoService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create Celery app
celery = Celery('subtitle_generator')

# Configure Celery
celery.conf.update(
    broker_url=os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
    result_backend=os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0'),
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    # CPU optimization settings
   
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=1000,
)

# Initialize services
mongo_service = MongoService()

@celery.task(bind=True, max_retries=3, default_retry_delay=60)
def process_single_video_task(self, task_data: Dict):
    """Process a single video with error handling and progress tracking."""
    task_id = task_data.get('task_id')
    job_id = task_data.get('job_id')
    url = task_data.get('url')
    episode_number = task_data.get('episode_number', 1)
    
    logger.info(f"Starting task {task_id} for job {job_id}: {url} (Episode {episode_number})")
    
    try:
        # Update task status to processing
        mongo_service.update_task_status(task_id, 'processing', {
            'started_at': time.time(),
            'worker_id': self.request.id
        })
        
        # Update job progress
        mongo_service.increment_job_progress(job_id, 'processing')
        
        # Call transcription service via HTTP
        import httpx
        
        language = task_data.get('language', 'auto')
        enable_translation = task_data.get('enable_translation', False)
        enable_transliteration = task_data.get('enable_transliteration', False)
        show_name = task_data.get('show_name', '')
        
        # Create unique session ID for this task
        session_id = f"{show_name}_{episode_number}"
        
        # Call transcription service
        async def call_transcription_service():
            async with httpx.AsyncClient(timeout=1800) as client:  # 30 min timeout
                data = {
                    "youtube_url": url,
                    "language": language,
                    "enable_translation": enable_translation,
                    "enable_transliteration": enable_transliteration,
                    "show_name": show_name
                }
                
                response = await client.post(
                    "http://transcription-service:8001/youtube/process-youtube/",
                    data=data
                )
                
                if response.status_code != 200:
                    raise Exception(f"Transcription service error: {response.text}")
                
                return response.json()
        
        # Run the async call
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(call_transcription_service())
        finally:
            loop.close()
        
        # Extract results
        download_urls = result.get('download_urls', {})
        generated_files = result.get('generated_files', [])
        estimated_cost = result.get('video_info', {}).get('estimated_cost', 2.0)
        
        # Update task as completed
        task_result = {
            'url': url,
            'episode_number': episode_number,
            'session_id': session_id,
            'download_urls': download_urls,
            'generated_files': generated_files,
            'estimated_cost': round(estimated_cost, 2),
            'completed_at': time.time()
        }
        
        mongo_service.update_task_status(task_id, 'completed', task_result)
        mongo_service.increment_job_progress(job_id, 'completed')
        
        logger.info(f"Task {task_id} completed successfully")
        return task_result
        
    except Exception as exc:
        logger.error(f"Task {task_id} failed: {str(exc)}")
        
        # Handle specific errors
        error_message = str(exc)
        if "YouTube URL processing not supported" in error_message:
            error_message = "YouTube URL processing not supported by current API"
        elif "timed out" in error_message.lower():
            error_message = "Processing timed out - video may be too long"
        
        # Update task as failed
        mongo_service.update_task_status(task_id, 'failed', {
            'error': error_message,
            'failed_at': time.time()
        })
        mongo_service.increment_job_progress(job_id, 'failed')
        
        # Retry logic
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying task {task_id} (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60 * (2 ** self.request.retries))
        
        return {
            'url': url,
            'episode_number': episode_number,
            'success': False,
            'error': error_message
        }

@celery.task
def process_bulk_videos_task(job_id: str, urls: List[str], options: Dict):
    """Coordinate bulk video processing by creating individual tasks."""
    logger.info(f"Starting bulk job {job_id} with {len(urls)} URLs")
    
    try:
        # Create individual tasks for each URL
        task_ids = []
        
        for i, url in enumerate(urls):
            episode_number = i + 1  # Episodes start from 1
            task_id = f"{job_id}_task_{i}"
            task_data = {
                'task_id': task_id,
                'job_id': job_id,
                'url': url,
                'episode_number': episode_number,
                'index': i,
                **options
            }
            
            # Store task in MongoDB
            mongo_service.create_task(task_id, job_id, url, task_data)
            
            # Queue the task
            process_single_video_task.delay(task_data)
            task_ids.append(task_id)
            
            # Small delay to prevent overwhelming the API
            time.sleep(0.5)
        
        logger.info(f"Queued {len(task_ids)} tasks for job {job_id}")
        return {'job_id': job_id, 'task_ids': task_ids}
        
    except Exception as e:
        logger.error(f"Error setting up bulk job {job_id}: {str(e)}")
        mongo_service.update_job_status(job_id, 'failed', {'error': str(e)})
        raise e

@celery.task
def process_bulk_synopsis_task(job_id: str, urls: List[str], options: Dict):
    """
    Coordinate bulk synopsis processing and generate show summary.
    
    Args:
        job_id: Unique job identifier
        urls: List of YouTube URLs to process
        options: Processing options (show_name, etc.)
    """
    logger.info(f"Starting bulk synopsis job {job_id} with {len(urls)} URLs")
    
    try:
        show_name = options.get('show_name', 'show')
        
        # Create individual tasks for each URL
        task_ids = []
        
        for i, url in enumerate(urls):
            episode_number = i + 1  # Episodes start from 1
            task_id = f"{job_id}_synopsis_task_{i}"
            task_data = {
                'task_id': task_id,
                'job_id': job_id,
                'url': url,
                'episode_number': episode_number,
                'index': i,
                **options
            }
            
            # Store task in MongoDB
            mongo_service.create_task(task_id, job_id, url, task_data)
            
            # Queue the synopsis task
            process_single_synopsis_task.delay(task_data)
            task_ids.append(task_id)
            
            # Small delay to prevent overwhelming the API
            time.sleep(0.5)
        
        # Schedule the show summary generation task to run after all episodes are done
        generate_show_summary_task.apply_async(
            args=[job_id, show_name],
            countdown=30  # Wait 30 seconds to let episode tasks start
        )
        
        logger.info(f"Queued {len(task_ids)} synopsis tasks for job {job_id}")
        return {'job_id': job_id, 'task_ids': task_ids}
        
    except Exception as e:
        logger.error(f"Error setting up bulk synopsis job {job_id}: {str(e)}")
        mongo_service.update_job_status(job_id, 'failed', {'error': str(e)})
        raise e

@celery.task
def generate_show_summary_task(job_id: str, show_name: str):
    """
    Generate show summary after all episode synopses are complete.
    
    Args:
        job_id: Job identifier
        show_name: Name of the show
    """
    logger.info(f"Starting show summary generation for job {job_id}")
    
    try:
        # Wait for all episode synopsis tasks to complete
        max_wait_time = 1800  # 30 minutes max wait
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            job_status = mongo_service.get_job_status(job_id)
            if not job_status:
                logger.error(f"Job {job_id} not found")
                return
            
            progress = job_status.get('progress', {})
            if progress.get('processing', 0) == 0 and progress.get('pending', 0) == 0:
                # All episode tasks are done
                break
            
            logger.info(f"Waiting for episode tasks to complete... "
                       f"Pending: {progress.get('pending', 0)}, "
                       f"Processing: {progress.get('processing', 0)}")
            time.sleep(30)
        
        # Get all completed episode synopses
        tasks = mongo_service.get_job_tasks(job_id)
        completed_synopses = []
        
        for task in tasks:
            if task.get('status') == 'completed' and task.get('result', {}).get('synopsis'):
                completed_synopses.append({
                    'episode_number': task['result']['episode_number'],
                    'synopsis': task['result']['synopsis']
                })
        
        if not completed_synopses:
            logger.warning(f"No completed synopses found for job {job_id}")
            return
        
        # Sort by episode number
        completed_synopses.sort(key=lambda x: x['episode_number'])
        
        # Generate show summary
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            summary_text = loop.run_until_complete(
                synopsis_service.generate_show_summary(
                    completed_synopses, show_name, job_id
                )
            )
        finally:
            loop.close()
        
        # Create zip file with all synopsis files
        zip_path = create_synopsis_zip_file(job_id, show_name, completed_synopses, summary_text)
        
        # Update job with summary completion
        mongo_service.update_job_status(job_id, 'completed', {
            'show_summary': summary_text,
            'zip_file_path': str(zip_path),
            'summary_completed_at': time.time()
        })
        
        logger.info(f"Show summary generation completed for job {job_id}")
        
    except Exception as e:
        logger.error(f"Error generating show summary for job {job_id}: {str(e)}")
        mongo_service.update_job_status(job_id, 'failed', {
            'summary_error': str(e),
            'summary_failed_at': time.time()
        })

def create_synopsis_zip_file(job_id: str, show_name: str, episode_synopses: List[Dict], show_summary: str) -> Path:
    """
    Create a zip file containing all synopsis files.
    
    Args:
        job_id: Job identifier
        show_name: Name of the show
        episode_synopses: List of episode synopsis data
        show_summary: Overall show summary text
    
    Returns:
        Path to the created zip file
    """
    from config import Config
    
    try:
        config = Config()
        zip_filename = f"{show_name}_synopsis_collection.zip"
        zip_path = config.OUTPUT_DIR / zip_filename
        
        logger.info(f"Creating synopsis zip file: {zip_path}")
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add individual episode synopsis files
            for ep_data in episode_synopses:
                episode_filename = f"{show_name}_{ep_data['episode_number']}_synopsis.txt"
                episode_file_path = config.OUTPUT_DIR / episode_filename
                
                if episode_file_path.exists():
                    zipf.write(episode_file_path, episode_filename)
                    logger.info(f"Added {episode_filename} to zip")
            
            # Add show summary file
            summary_filename = f"{show_name}_full_synopsis.txt"
            summary_file_path = config.OUTPUT_DIR / summary_filename
            
            if summary_file_path.exists():
                zipf.write(summary_file_path, summary_filename)
                logger.info(f"Added {summary_filename} to zip")
        
        logger.info(f"Synopsis zip file created successfully: {zip_path}")
        return zip_path
        
    except Exception as e:
        logger.error(f"Error creating synopsis zip file: {str(e)}")
        raise e

@celery.task
def cleanup_old_files_task():
    """Periodic task to clean up old files."""
    try:
        from utils.file_utils import FileUtils
        file_utils = FileUtils()
        
        # Clean up files older than 24 hours
        asyncio.run(file_utils.cleanup_old_files(24))
        
        # Clean up old MongoDB records (older than 7 days)
        mongo_service.cleanup_old_records(7)
        
        logger.info("Cleanup task completed")
        
    except Exception as e:
        logger.error(f"Cleanup task failed: {str(e)}")

# Configure periodic tasks
celery.conf.beat_schedule = {
    'cleanup-old-files': {
        'task': 'celery_app.cleanup_old_files_task',
        'schedule': 60 * 60 * 6,  # Run every 6 hours
    },
}
celery.conf.timezone = 'UTC'