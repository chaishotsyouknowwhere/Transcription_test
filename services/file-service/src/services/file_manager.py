from pathlib import Path
import logging
import sys

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from shared.config.settings import Config

logger = logging.getLogger(__name__)

class FileManager:
    """File manager for file service."""
    
    def __init__(self):
        self.config = Config()
    
    def get_srt_file_path(self, filename: str) -> Path:
        """Get path to SRT file."""
        srt_path = self.config.OUTPUT_DIR / filename
        return srt_path if srt_path.exists() else None
    
    def get_synopsis_file_path(self, filename: str) -> Path:
        """Get path to synopsis file."""
        synopsis_path = self.config.OUTPUT_DIR / filename
        return synopsis_path if synopsis_path.exists() else None
    
    def list_files_for_job(self, job_id: str) -> list:
        """List all files for a specific job."""
        files = []
        for file_path in self.config.OUTPUT_DIR.glob(f"*{job_id}*"):
            if file_path.is_file():
                files.append({
                    "filename": file_path.name,
                    "path": str(file_path),
                    "size": file_path.stat().st_size
                })
        return files
