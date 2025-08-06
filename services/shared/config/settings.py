import os
from pathlib import Path

class Config:
    """Base configuration settings."""
    
    # Directories
    BASE_DIR = Path(__file__).parent.parent.parent
    OUTPUT_DIR = BASE_DIR / "shared_data" / "generated_srts"
    TEMP_DIR = BASE_DIR / "shared_data" / "temp"
    
    # Gemini API settings
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-pro")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    
    # File settings
    MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 500 * 1024 * 1024))  # 500MB default
    GEMINI_MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024  # 2GB Gemini limit
    ALLOWED_EXTENSIONS = [".mp4"]
    
    # API settings
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", 8000))
    
    # Cleanup settings
    CLEANUP_AFTER_HOURS = int(os.getenv("CLEANUP_AFTER_HOURS", 24))
    
    # Cost settings
    GEMINI_COST_PER_MINUTE = float(os.getenv("GEMINI_COST_PER_MINUTE", 0.075))
    
    # Redis/Celery settings
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    
    # MongoDB settings
    MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://admin:password123@localhost:27017/subtitles_db?authSource=admin")
    
    # Processing limits
    MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", 3))
    MAX_WORKER_CONCURRENCY = int(os.getenv("MAX_WORKER_CONCURRENCY", 2))
    CELERY_TASK_TIMEOUT = int(os.getenv("CELERY_TASK_TIMEOUT", 900))
    
    # Audio settings (for audio service)
    AUDIO_FORMAT = "wav"
    AUDIO_SAMPLE_RATE = 16000
    
    @classmethod
    def ensure_directories(cls):
        """Ensure all required directories exist."""
        cls.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        cls.TEMP_DIR.mkdir(parents=True, exist_ok=True)
