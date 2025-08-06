from .settings import Config

class ServiceConfig(Config):
    """Base configuration for all services."""
    pass

class APIGatewayConfig(ServiceConfig):
    """Configuration for API Gateway service."""
    SERVICE_NAME = "api-gateway"
    SERVICE_PORT = 8000

class TranscriptionConfig(ServiceConfig):
    """Configuration for Transcription service."""
    SERVICE_NAME = "transcription-service"
    SERVICE_PORT = 8001

class SynopsisConfig(ServiceConfig):
    """Configuration for Synopsis service."""
    SERVICE_NAME = "synopsis-service"
    SERVICE_PORT = 8002

class JobConfig(ServiceConfig):
    """Configuration for Job service."""
    SERVICE_NAME = "job-service"
    SERVICE_PORT = 8003

class FileConfig(ServiceConfig):
    """Configuration for File service."""
    SERVICE_NAME = "file-service"
    SERVICE_PORT = 8004

class AudioConfig(ServiceConfig):
    """Configuration for Audio service."""
    SERVICE_NAME = "audio-service"
    SERVICE_PORT = 8005

