import asyncio
import os
import logging
import tempfile
import shutil
from pathlib import Path
from typing import Optional, List
import aiofiles
from fastapi import UploadFile
import datetime
import pandas as pd
import io

from ..config.settings import Config

logger = logging.getLogger(__name__)

class FileUtils:
    """Utility class for file operations."""
    
    def __init__(self):
        self.config = Config()
        # Ensure directories exist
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
    
    async def process_csv_file(self, upload_file: UploadFile) -> List[str]:
        """Process CSV file and extract YouTube URLs from 'url' column."""
        try:
            # Read CSV content
            csv_content = await upload_file.read()
            csv_string = csv_content.decode('utf-8')
            
            # Parse CSV using pandas
            df = pd.read_csv(io.StringIO(csv_string))
            
            # Validate CSV structure
            if 'url' not in df.columns:
                raise Exception("CSV must contain a 'url' column")
            
            # Extract URLs and clean them
            urls = []
            for idx, row in df.iterrows():
                url = str(row['url']).strip()
                if url and url != 'nan':  # Skip empty or NaN values
                    urls.append(url)
            
            if not urls:
                raise Exception("No valid URLs found in CSV")
            
            logger.info(f"Extracted {len(urls)} URLs from CSV")
            return urls
            
        except Exception as e:
            logger.error(f"Error processing CSV file: {str(e)}")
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
    
    def validate_file_type(self, filename: str) -> bool:
        """Validate if file type is supported."""
        file_extension = Path(filename).suffix.lower()
        return file_extension in self.config.ALLOWED_EXTENSIONS
    
    def get_file_size(self, file_path: str) -> int:
        """Get file size in bytes."""
        try:
            return Path(file_path).stat().st_size
        except Exception:
            return 0
