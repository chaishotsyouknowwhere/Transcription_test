# Video Subtitle Generator - Microservices Architecture

A scalable microservices-based application for generating subtitles from video files and YouTube URLs using Google Gemini AI.

## Architecture

### Services
- **API Gateway** (Port 8000) - Main entry point, authentication, request routing
- **Transcription Service** (Port 8001) - Video transcription using Gemini AI
- **Synopsis Service** (Port 8002) - Video synopsis generation
- **Job Service** (Port 8003) - Bulk processing with Celery
- **File Service** (Port 8004) - File downloads and management

### Infrastructure
- **Redis** - Message broker for Celery
- **MongoDB** - Job and task tracking
- **Celery Workers** - Async task processing

## Quick Start

1. **Clone and Setup**

