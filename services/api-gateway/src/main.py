from fastapi import FastAPI, HTTPException, Depends, Form, UploadFile, File
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import logging
import sys
from pathlib import Path

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent))
from .routes.auth import router as auth_router
from .routes.health import router as health_router
from .routes.proxy import router as proxy_router


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="API Gateway", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router, prefix="/auth", tags=["authentication"])
app.include_router(health_router, prefix="/health", tags=["health"])
app.include_router(proxy_router, tags=["proxy"])

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Video Subtitle Generator API (Microservices)",
        "version": "5.0.0",
        "architecture": "Microservices",
        "services": [
            "api-gateway",
            "transcription-service", 
            "synopsis-service",
            "job-service",
            "file-service"
        ],
        "features": [
            "Direct video processing",
            "YouTube URL processing",
            "Async bulk processing",
            "Synopsis generation",
            "Multi-language support",
            "Translation & Transliteration"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    config = APIGatewayConfig()
    uvicorn.run(app, host=config.API_HOST, port=config.SERVICE_PORT)
