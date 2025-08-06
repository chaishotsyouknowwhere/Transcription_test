from pydantic import BaseModel
from typing import Dict, List, Optional
from datetime import datetime

class JobProgress(BaseModel):
    pending: int = 0
    processing: int = 0
    completed: int = 0
    failed: int = 0

class BulkJob(BaseModel):
    job_id: str
    status: str
    total_urls: int
    urls: List[str]
    options: Dict
    progress: JobProgress
    created_at: float
    updated_at: float
    completed_at: Optional[float] = None

class TaskResult(BaseModel):
    url: str
    episode_number: int
    session_id: str
    download_urls: Dict[str, str]
    generated_files: List[str]
    estimated_cost: float
    completed_at: float
