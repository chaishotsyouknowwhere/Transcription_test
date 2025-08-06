import asyncio
import logging
from pathlib import Path
import subprocess
import os
import sys

# Add backend to path for imports
backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.config.settings import Config

logger = logging.getLogger(__name__)

class VideoProcessor:
    """Service for video file processing and information extraction."""
    
    def __init__(self):
        self.config = Config
    
    async def get_video_info(self, video_path: str) -> dict:
        """
        Get video information using ffprobe.
        
        Args:
            video_path: Path to the video file
            
        Returns:
            Dictionary with video information
        """
        try:
            # Use ffprobe to get video information
            cmd = [
                "ffprobe",
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                str(video_path)
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                logger.warning(f"ffprobe failed: {stderr.decode()}")
                return {"duration": 0, "size": 0}
            
            import json
            probe_data = json.loads(stdout.decode())
            
            # Extract duration and other info
            duration = float(probe_data.get("format", {}).get("duration", 0))
            size = int(probe_data.get("format", {}).get("size", 0))
            
            return {
                "duration": duration,
                "size": size,
                "format": probe_data.get("format", {}),
                "streams": probe_data.get("streams", [])
            }
            
        except Exception as e:
            logger.error(f"Error getting video info: {str(e)}")
            return {"duration": 0, "size": 0}
    
    def estimate_processing_cost(self, duration_minutes: float, enable_translation: bool = False, enable_transliteration: bool = False) -> float:
        """
        Estimate processing cost based on video duration and features.
        
        Args:
            duration_minutes: Video duration in minutes
            enable_translation: Whether translation is enabled
            enable_transliteration: Whether transliteration is enabled
            
        Returns:
            Estimated cost in USD
        """
        base_cost = duration_minutes * self.config.GEMINI_COST_PER_MINUTE
        total_cost = base_cost
        
        if enable_translation:
            total_cost += base_cost * 0.3  # Translation adds ~30% cost
        if enable_transliteration:
            total_cost += base_cost * 0.3  # Transliteration adds ~30% cost
            
        return total_cost

