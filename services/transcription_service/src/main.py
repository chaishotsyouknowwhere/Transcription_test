from fastapi import FastAPI, HTTPException, Depends, Form, UploadFile, File
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import logging
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent))

from services.transcription_service.src.routes.youtube import router as youtube_router
from services.transcription_service.src.routes.upload import router as upload_router
from shared.config.service_config import TranscriptionConfig

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Transcription Service", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(youtube_router, prefix="/youtube", tags=["youtube"])
app.include_router(upload_router, prefix="/upload", tags=["upload"])

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "transcription-service",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    import uvicorn
    config = TranscriptionConfig()
    uvicorn.run(app, host=config.API_HOST, port=config.SERVICE_PORT)
