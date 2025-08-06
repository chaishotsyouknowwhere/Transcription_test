"""
Thin wrapper that adapts your original GeminiTranscriptionService class
so the rest of the micro-service can call a stable interface.
"""

import sys
from pathlib import Path

backend_path = Path(__file__).parent.parent.parent.parent.parent
sys.path.append(str(backend_path))

from shared.config.settings import Config
from ..services.gemini_service import GeminiTranscriptionService as gt
from shared.utils.file_utils import FileUtils

class GeminiWrapper:
    def __init__(self) -> None:
        self.inner = gt()
        self.files = FileUtils()
        Config.ensure_directories()

    async def process_single_video(
        self,
        video_path: str,
        session_id: str,
        language: str,
        enable_translation: bool,
        enable_transliteration: bool,
        show_name: str,
        episode_number: int
    ) -> dict:
        return await self.inner.transcribe_video_to_srt(
            video_path,
            session_id,
            language,
            enable_translation,
            enable_transliteration,
            show_name,
            episode_number
        )

    async def process_youtube(
        self,
        youtube_url: str,
        session_id: str,
        language: str,
        enable_translation: bool,
        enable_transliteration: bool,
        show_name: str,
        episode_number: int
    ) -> dict:
        return await self.inner.transcribe_youtube_to_srt(
            youtube_url,
            session_id,
            language,
            enable_translation,
            enable_transliteration,
            show_name,
            episode_number
        )

    def estimate_cost(self, minutes: float) -> float:
        return self.inner.estimate_cost(minutes)
