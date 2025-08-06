from fastapi import FastAPI, HTTPException, Depends, Form, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
import logging
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent))

from .routes.jobs import router as jobs_router
from .routes.status import router as status_router
from shared.config.service_config import JobConfig

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Job Service", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(jobs_router, prefix="/jobs", tags=["jobs"])
app.include_router(status_router, prefix="/status", tags=["status"])

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "job-service",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    import uvicorn
    config = JobConfig()
    uvicorn.run(app, host=config.API_HOST, port=config.SERVICE_PORT)
