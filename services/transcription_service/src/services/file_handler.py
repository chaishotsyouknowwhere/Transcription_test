import asyncio
import os
import logging
import aiofiles
from pathlib import Path
from typing import Optional
from fastapi import UploadFile
import sys

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from shared.config.settings import Config

logger = logging.getLogger(__name__)

class FileHandler:
    """File handler for transcription service."""
    
    def __init__(self):
        self.config = Config()
        self.config.ensure_directories()
    
    async def save_uploaded_file(self, upload_file: UploadFile, session_id: str) -> str:
        """Save uploaded file to temporary directory."""
        try:
            # Validate file size
            content = await upload_file.read()
            if len(content) > self.config.MAX_FILE_SIZE:
                raise Exception(f"File too large. Max size: {self.config.MAX_FILE_SIZE / (1024*1024):.1f}MB")
            
            # Reset file pointer
            await upload_file.seek(0)
            
            # Generate temporary file path
            file_extension = Path(upload_file.filename).suffix
            temp_filename = f"{session_id}{file_extension}"
            temp_path = self.config.TEMP_DIR / temp_filename
            
            logger.info(f"Saving uploaded file to {temp_path}")
            
            # Save file asynchronously
            async with aiofiles.open(temp_path, 'wb') as f:
                content = await upload_file.read()
                await f.write(content)
            
            # Verify file was saved
            if not temp_path.exists():
                raise Exception("Failed to save uploaded file")
            
            logger.info(f"File saved successfully: {temp_path}")
            return str(temp_path)
            
        except Exception as e:
            logger.error(f"Error saving uploaded file: {str(e)}")
            raise e
    
    async def cleanup_temp_files(self, *file_paths: str):
        """Clean up temporary files."""
        for file_path in file_paths:
            if file_path and Path(file_path).exists():
                try:
                    await asyncio.get_event_loop().run_in_executor(
                        None, os.remove, file_path
                    )
                    logger.info(f"Cleaned up temporary file: {file_path}")
                except Exception as e:
                    logger.warning(f"Failed to clean up {file_path}: {str(e)}")
