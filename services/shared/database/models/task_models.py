from pydantic import BaseModel
from typing import Dict, Optional

class VideoTask(BaseModel):
    task_id: str
    job_id: str
    url: str
    status: str
    task_data: Dict
    created_at: float
    updated_at: float
    result: Optional[Dict] = None
