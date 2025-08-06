import logging
import time
from typing import Dict, List, Optional, Any
from pymongo import MongoClient
from pymongo.collection import Collection
from datetime import datetime, timedelta
import os

logger = logging.getLogger(__name__)

class MongoService:
    """Service for MongoDB operations to track job and task progress."""
    
    def __init__(self):
        self.client = None
        self.db = None
        self.bulk_jobs: Collection = None
        self.video_tasks: Collection = None
        self._connect()
    
    def _connect(self):
        """Connect to MongoDB."""
        try:
            mongodb_url = os.getenv('MONGODB_URL', 'mongodb://localhost:27017/subtitle_generator')
            self.client = MongoClient(mongodb_url, serverSelectionTimeoutMS=5000)
            
            # Test connection
            self.client.admin.command('ping')
            
            self.db = self.client.subtitles_db
            self.bulk_jobs = self.db.bulk_jobs
            self.video_tasks = self.db.video_tasks
            
            logger.info("Connected to MongoDB successfully")
            
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {str(e)}")
            # Continue without MongoDB for local development
            self.client = None
    
    def create_job(self, job_id: str, urls: List[str], options: Dict) -> bool:
        """Create a new bulk processing job."""
        if not self.client:
            return False
            
        try:
            job_doc = {
                'job_id': job_id,
                'status': 'created',
                'total_urls': len(urls),
                'urls': urls,
                'options': options,
                'progress': {
                    'pending': len(urls),
                    'processing': 0,
                    'completed': 0,
                    'failed': 0
                },
                'created_at': time.time(),
                'updated_at': time.time()
            }
            
            self.bulk_jobs.insert_one(job_doc)
            logger.info(f"Created job {job_id} with {len(urls)} URLs")
            return True
            
        except Exception as e:
            logger.error(f"Error creating job {job_id}: {str(e)}")
            return False
    
    def create_task(self, task_id: str, job_id: str, url: str, task_data: Dict) -> bool:
        """Create a new video task."""
        if not self.client:
            return False
            
        try:
            task_doc = {
                'task_id': task_id,
                'job_id': job_id,
                'url': url,
                'status': 'pending',
                'task_data': task_data,
                'created_at': time.time(),
                'updated_at': time.time()
            }
            
            self.video_tasks.insert_one(task_doc)
            return True
            
        except Exception as e:
            logger.error(f"Error creating task {task_id}: {str(e)}")
            return False
    
    def update_task_status(self, task_id: str, status: str, result_data: Optional[Dict] = None) -> bool:
        """Update task status and result data."""
        if not self.client:
            return False
            
        try:
            update_doc = {
                'status': status,
                'updated_at': time.time()
            }
            
            if result_data:
                update_doc['result'] = result_data
            
            self.video_tasks.update_one(
                {'task_id': task_id},
                {'$set': update_doc}
            )
            return True
            
        except Exception as e:
            logger.error(f"Error updating task {task_id}: {str(e)}")
            return False
    
    def update_job_status(self, job_id: str, status: str, result_data: Optional[Dict] = None) -> bool:
        """Update job status."""
        if not self.client:
            return False
            
        try:
            update_doc = {
                'status': status,
                'updated_at': time.time()
            }
            
            if result_data:
                update_doc.update(result_data)
            
            self.bulk_jobs.update_one(
                {'job_id': job_id},
                {'$set': update_doc}
            )
            return True
            
        except Exception as e:
            logger.error(f"Error updating job {job_id}: {str(e)}")
            return False
    
    def increment_job_progress(self, job_id: str, progress_type: str) -> bool:
        """Increment job progress counters."""
        if not self.client:
            return False
            
        try:
            # Determine which counters to update
            inc_doc = {}
            if progress_type == 'processing':
                inc_doc = {'progress.pending': -1, 'progress.processing': 1}
            elif progress_type == 'completed':
                inc_doc = {'progress.processing': -1, 'progress.completed': 1}
            elif progress_type == 'failed':
                inc_doc = {'progress.processing': -1, 'progress.failed': 1}
            
            if inc_doc:
                self.bulk_jobs.update_one(
                    {'job_id': job_id},
                    {
                        '$inc': inc_doc,
                        '$set': {'updated_at': time.time()}
                    }
                )
                
                # Check if job is complete
                job = self.bulk_jobs.find_one({'job_id': job_id})
                if job:
                    progress = job.get('progress', {})
                    if progress.get('pending', 0) == 0 and progress.get('processing', 0) == 0:
                        # Job is complete
                        final_status = 'completed' if progress.get('failed', 0) == 0 else 'partial'
                        self.update_job_status(job_id, final_status, {
                            'completed_at': time.time()
                        })
            
            return True
            
        except Exception as e:
            logger.error(f"Error updating job progress {job_id}: {str(e)}")
            return False
    
    def get_job_status(self, job_id: str) -> Optional[Dict]:
        """Get job status and progress."""
        if not self.client:
            return None
            
        try:
            job = self.bulk_jobs.find_one({'job_id': job_id})
            if job:
                # Remove MongoDB _id field
                job.pop('_id', None)
                return job
            return None
            
        except Exception as e:
            logger.error(f"Error getting job status {job_id}: {str(e)}")
            return None
    
    def get_job_tasks(self, job_id: str) -> List[Dict]:
        """Get all tasks for a job."""
        if not self.client:
            return []
            
        try:
            tasks = list(self.video_tasks.find(
                {'job_id': job_id},
                {'_id': 0}  # Exclude MongoDB _id field
            ).sort('created_at', 1))
            return tasks
            
        except Exception as e:
            logger.error(f"Error getting job tasks {job_id}: {str(e)}")
            return []
    
    def get_job_results(self, job_id: str) -> Dict:
        """Get complete job results including all task results."""
        if not self.client:
            return {'error': 'MongoDB not available'}
            
        try:
            job = self.get_job_status(job_id)
            if not job:
                return {'error': 'Job not found'}
            
            tasks = self.get_job_tasks(job_id)
            
            # Compile results
            results = []
            summary = {
                'total_urls': job.get('total_urls', 0),
                'successful': 0,
                'failed': 0,
                'total_estimated_cost': 0
            }
            
            for task in tasks:
                task_result = {
                    'url': task.get('url', ''),
                    'status': task.get('status', 'unknown'),
                    'task_id': task.get('task_id', '')
                }
                
                if task.get('status') == 'completed' and task.get('result'):
                    result = task['result']
                    task_result.update({
                        'success': True,
                        'session_id': result.get('session_id', ''),
                        'download_urls': result.get('download_urls', {}),
                        'generated_files': result.get('generated_files', []),
                        'estimated_cost': result.get('estimated_cost', 0),
                        'episode_number': result.get('episode_number', 1)
                    })
                    summary['successful'] += 1
                    summary['total_estimated_cost'] += result.get('estimated_cost', 0)
                else:
                    task_result.update({
                        'success': False,
                        'error': task.get('result', {}).get('error', 'Processing failed')
                    })
                    summary['failed'] += 1
                
                results.append(task_result)
            
            return {
                'job': job,
                'results': results,
                'summary': summary
            }
            
        except Exception as e:
            logger.error(f"Error getting job results {job_id}: {str(e)}")
            return {'error': str(e)}
    
    def cleanup_old_records(self, days: int):
        """Clean up old job and task records."""
        if not self.client:
            return
            
        try:
            cutoff_time = time.time() - (days * 24 * 60 * 60)
            
            # Delete old jobs
            job_result = self.bulk_jobs.delete_many({
                'created_at': {'$lt': cutoff_time}
            })
            
            # Delete old tasks
            task_result = self.video_tasks.delete_many({
                'created_at': {'$lt': cutoff_time}
            })
            
            logger.info(f"Cleaned up {job_result.deleted_count} old jobs and {task_result.deleted_count} old tasks")
            
        except Exception as e:
            logger.error(f"Error cleaning up old records: {str(e)}")
    
    def get_active_jobs_count(self) -> int:
        """Get count of active (non-completed) jobs."""
        if not self.client:
            return 0
            
        try:
            count = self.bulk_jobs.count_documents({
                'status': {'$in': ['created', 'processing', 'partial']}
            })
            return count
            
        except Exception as e:
            logger.error(f"Error getting active jobs count: {str(e)}")
            return 0
