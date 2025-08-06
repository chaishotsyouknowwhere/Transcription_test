from fastapi import APIRouter
import httpx
import asyncio
import os

router = APIRouter()

@router.get("/")
async def health_check():
    """Health check for API Gateway and all services."""
    services = {
        "transcription-service": f"{os.getenv('TRANSCRIPTION_SERVICE_URL')}/health",
        "synopsis-service": f"{os.getenv('SYNOPSIS_SERVICE_URL')}/health",
        "job-service": f"{os.getenv('JOB_SERVICE_URL')}/health",
        "file-service": f"{os.getenv('FILE_SERVICE_URL')}/health"
    }
    
    async def check_service(name: str, url: str):
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(url)
                return name, "healthy" if response.status_code == 200 else "unhealthy"
        except Exception as e:
            return name, f"unreachable ({str(e)})"
    
    # Check all services concurrently
    results = await asyncio.gather(*(check_service(name, url) for name, url in services.items()))
    service_status = dict(results)
    
    return {
        "status": "healthy",
        "service": "api-gateway",
        "version": "1.0.0",
        "services": service_status
    }
