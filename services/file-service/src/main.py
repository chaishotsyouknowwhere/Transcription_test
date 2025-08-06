from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import logging
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent))

from .routes.download import router as download_router
from shared.config.service_config import FileConfig

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="File Service", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(download_router, prefix="/download", tags=["download"])

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "file-service",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    import uvicorn
    config = FileConfig()
    uvicorn.run(app, host=config.API_HOST, port=config.SERVICE_PORT)
