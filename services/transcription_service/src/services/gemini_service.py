# This is your complete GeminiTranscriptionService class with modifications for imports

import asyncio
import logging
from pathlib import Path
import google.generativeai as genai
from typing import Optional, Dict, Any
import datetime
import os
import json
import time
import re
import sys
from os import getenv
from dotenv import load_dotenv 
load_dotenv(override = True) 

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from shared.config.settings import Config

logger = logging.getLogger(__name__)

class GeminiTranscriptionService:
    """Service for transcribing videos using Google Gemini."""
    
    def __init__(self):
        self.config = Config()
        self.model = None
        self.api_key_configured = False
        self._setup_gemini()
    
    def _setup_gemini(self):
        """Setup Gemini API."""
        try:
            api_key = getenv("GEMINI_API_KEY")
            if not api_key:
                logger.warning("GEMINI_API_KEY environment variable not set. Service will not be functional.")
                self.api_key_configured = False
                return
            
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-2.5-pro')  # Use 2.5 Pro
            self.api_key_configured = True
            logger.info("Gemini 2.5 Pro model configured successfully")
            
        except Exception as e:
            logger.error(f"Failed to setup Gemini: {str(e)}")
            self.api_key_configured = False

    async def transcribe_youtube_to_srt(
        self, 
        youtube_url: str, 
        session_id: str, 
        language: str = "auto",
        enable_translation: bool = False,
        enable_transliteration: bool = False,
        show_name: str = None,
        episode_number: int = 1
    ) -> dict:
        """
        Transcribe YouTube video URL directly using Gemini and generate SRT subtitle file(s).
        
        Args:
            youtube_url: YouTube video URL
            session_id: Unique session identifier
            language: Language code for transcription
            enable_translation: Whether to generate English translation
            enable_transliteration: Whether to generate transliterated version
            show_name: Show name for file naming
            episode_number: Episode number for file naming
        
        Returns:
            Dictionary with paths to generated SRT files
        """
        try:
            # Check if API key is configured
            if not self.api_key_configured:
                raise Exception("Gemini API key is not configured. Please set GEMINI_API_KEY environment variable.")
            
            # Generate output SRT paths
            results = {}
            
            logger.info(f"Starting Gemini YouTube transcription for {youtube_url}")
            logger.info(f"Show: {show_name}, Episode: {episode_number}")
            logger.info(f"Translation: {enable_translation}, Transliteration: {enable_transliteration}")
            
            # Prepare language instruction
            language_instruction = self._get_language_instruction(language)
            
            # Generate original transcription
            original_prompt = self._create_transcription_prompt(language_instruction)
            
            # Run transcription in thread pool with timeout
            loop = asyncio.get_event_loop()
            
            # Set timeout for YouTube processing (usually faster than file upload)
            timeout_seconds = 900  # 15 minutes for YouTube videos
            
            try:
                logger.info(f"Starting YouTube transcription with {timeout_seconds}s timeout")
                original_result = await asyncio.wait_for(
                    loop.run_in_executor(
                        None, 
                        self._transcribe_youtube_with_gemini, 
                        youtube_url, 
                        original_prompt
                    ),
                    timeout=timeout_seconds
                )
            except asyncio.TimeoutError:
                logger.error(f"YouTube transcription timed out after {timeout_seconds} seconds")
                raise Exception(f"Transcription timed out after {timeout_seconds} seconds. The video might be too long or complex.")
            
            # Fix timestamps and save original SRT
            original_srt_path = self.config.OUTPUT_DIR / f"{show_name}_{episode_number}_telugu.srt"
            original_srt_content = self._parse_gemini_response_to_srt(original_result)
            fixed_srt_content = self._fix_srt_timestamps(original_srt_content)
            
            with open(original_srt_path, 'w', encoding='utf-8') as f:
                f.write(fixed_srt_content)
            
            results['original'] = str(original_srt_path)
            logger.info(f"Original transcription saved: {original_srt_path}")
            
            # Generate transliteration if requested (from original SRT, not video)
            if enable_transliteration and language in ['te', 'hi', 'ta', 'bn', 'gu', 'kn', 'ml', 'mr', 'pa']:
                try:
                    logger.info("Generating transliteration from original SRT text...")
                    transliteration_prompt = self._create_transliteration_from_srt_prompt(language_instruction, fixed_srt_content)
                    
                    transliteration_result = await loop.run_in_executor(
                        None,
                        self._generate_translation,  # Text-only processing with retries
                        transliteration_prompt
                    )
                    
                    transliteration_srt_path = self.config.OUTPUT_DIR / f"{show_name}_{episode_number}_tinglish.srt"
                    transliteration_srt_content = self._parse_gemini_response_to_srt(transliteration_result)
                    fixed_transliteration_content = self._fix_srt_timestamps(transliteration_srt_content)
                    
                    with open(transliteration_srt_path, 'w', encoding='utf-8') as f:
                        f.write(fixed_transliteration_content)
                    
                    results['transliterated'] = str(transliteration_srt_path)
                    logger.info(f"Transliterated version saved: {transliteration_srt_path}")
                    
                except Exception as e:
                    logger.error(f"Transliteration failed: {str(e)}")
                    logger.info("Continuing without transliteration...")
                    # Don't fail the entire process, just skip transliteration
            
            # Generate translation if requested (from original SRT, not video)
            if enable_translation:
                try:
                    logger.info("Generating English translation from original SRT text...")
                    
                    # Add longer delay before translation to avoid rate limiting
                    # since we've already made 2 API calls (original + transliteration)
                    import time
                    logger.info("Waiting 5 seconds before translation to avoid rate limiting...")
                    time.sleep(5)
                    
                    translation_prompt = self._create_translation_prompt(language_instruction, fixed_srt_content)
                    
                    translation_result = await loop.run_in_executor(
                        None,
                        self._generate_translation,  # Text-only processing with retries
                        translation_prompt
                    )
                    
                    translation_srt_path = self.config.OUTPUT_DIR / f"{show_name}_{episode_number}_english.srt"
                    translation_srt_content = self._parse_gemini_response_to_srt(translation_result)
                    fixed_translation_content = self._fix_srt_timestamps(translation_srt_content)
                    
                    with open(translation_srt_path, 'w', encoding='utf-8') as f:
                        f.write(fixed_translation_content)
                    
                    results['translated'] = str(translation_srt_path)
                    logger.info(f"English translation saved: {translation_srt_path}")
                    
                except Exception as e:
                    logger.error(f"Translation failed: {str(e)}")
                    logger.info("Continuing without translation...")
                    # Don't fail the entire process, just skip translation
            
            logger.info(f"All YouTube transcription tasks completed for session {session_id}")
            return results
            
        except Exception as e:
            logger.error(f"Error during YouTube Gemini transcription: {str(e)}")
            raise e
    
    async def transcribe_video_to_srt(
        self, 
        video_path: str, 
        session_id: str, 
        language: str = "auto",
        enable_translation: bool = False,
        enable_transliteration: bool = False,
        show_name: str = None,
        episode_number: int = 1
    ) -> dict:
        """
        Transcribe video file directly using Gemini and generate SRT subtitle file(s).
        
        Args:
            video_path: Path to the video file
            session_id: Unique session identifier
            language: Language code for transcription
            enable_translation: Whether to generate English translation
            enable_transliteration: Whether to generate transliterated version
            show_name: Show name for file naming
            episode_number: Episode number for file naming
        
        Returns:
            Dictionary with paths to generated SRT files
        """
        try:
            # Check if API key is configured
            if not self.api_key_configured:
                raise Exception("Gemini API key is not configured. Please set GEMINI_API_KEY environment variable.")
            
            # Generate output SRT paths
            results = {}
            
            logger.info(f"Starting Gemini transcription for {video_path}")
            logger.info(f"Show: {show_name}, Episode: {episode_number}")
            logger.info(f"Translation: {enable_translation}, Transliteration: {enable_transliteration}")
            
            # Validate video file
            if not os.path.exists(video_path):
                raise Exception(f"Video file not found: {video_path}")
            
            file_size = os.path.getsize(video_path)
            if file_size == 0:
                raise Exception("Video file is empty")
            
            logger.info(f"Video file validated: {file_size} bytes ({file_size/(1024*1024):.1f} MB)")
            
            # Check file size limit (Gemini has 2GB limit)
            if file_size > 2 * 1024 * 1024 * 1024:  # 2GB
                raise Exception("Video file too large. Maximum size is 2GB for Gemini API.")
            
            # Get video duration for timeout calculation
            video_info = await self.get_video_info(video_path)
            video_duration_minutes = video_info.get("duration", 0) / 60
            logger.info(f"Video duration: {video_duration_minutes:.1f} minutes")
            
            # Check video length limits
            if video_duration_minutes > 30:  # 30 minutes max
                raise Exception(f"Video too long ({video_duration_minutes:.1f} minutes). Maximum supported length is 30 minutes. Please break into shorter segments.")
            
            if video_duration_minutes > 15:  # Warn for long videos
                logger.warning(f"Long video detected ({video_duration_minutes:.1f} minutes). Processing may take 10-20 minutes.")
            
            # Prepare language instruction
            language_instruction = self._get_language_instruction(language)
            
            # Generate original transcription
            original_prompt = self._create_transcription_prompt(language_instruction)
            
            # Run transcription in thread pool with timeout
            loop = asyncio.get_event_loop()
            
            # Set timeout based on video length (rough estimate: 2 minutes per minute of video for 2.5 Pro)
            timeout_seconds = max(600, video_duration_minutes * 120)  # At least 10 minutes, or 2min per video minute
            
            try:
                logger.info(f"Starting transcription with {timeout_seconds}s timeout")
                original_result = await asyncio.wait_for(
                    loop.run_in_executor(
                        None, 
                        self._transcribe_with_gemini, 
                        video_path, 
                        original_prompt
                    ),
                    timeout=timeout_seconds
                )
            except asyncio.TimeoutError:
                logger.error(f"Original transcription timed out after {timeout_seconds} seconds")
                raise Exception(f"Transcription timed out after {timeout_seconds} seconds. Try with a shorter video or break it into segments.")
            
            # Fix timestamps and save original SRT
            original_srt_path = self.config.OUTPUT_DIR / f"{show_name}_{episode_number}_telugu.srt"
            original_srt_content = self._parse_gemini_response_to_srt(original_result)
            fixed_srt_content = self._fix_srt_timestamps(original_srt_content)
            
            with open(original_srt_path, 'w', encoding='utf-8') as f:
                f.write(fixed_srt_content)
            
            results['original'] = str(original_srt_path)
            logger.info(f"Original transcription saved: {original_srt_path}")
            
            # Generate transliteration if requested (from original SRT, not video)
            if enable_transliteration and language in ['te', 'hi', 'ta', 'bn', 'gu', 'kn', 'ml', 'mr', 'pa']:
                try:
                    logger.info("Generating transliteration from original SRT text...")
                    transliteration_prompt = self._create_transliteration_from_srt_prompt(language_instruction, fixed_srt_content)
                    
                    transliteration_result = await loop.run_in_executor(
                        None,
                        self._generate_translation,  # Text-only processing with retries
                        transliteration_prompt
                    )
                    
                    transliteration_srt_path = self.config.OUTPUT_DIR / f"{show_name}_{episode_number}_tinglish.srt"
                    transliteration_srt_content = self._parse_gemini_response_to_srt(transliteration_result)
                    fixed_transliteration_content = self._fix_srt_timestamps(transliteration_srt_content)
                    
                    with open(transliteration_srt_path, 'w', encoding='utf-8') as f:
                        f.write(fixed_transliteration_content)
                    
                    results['transliterated'] = str(transliteration_srt_path)
                    logger.info(f"Transliterated version saved: {transliteration_srt_path}")
                    
                except Exception as e:
                    logger.error(f"Transliteration failed: {str(e)}")
                    logger.info("Continuing without transliteration...")
                    # Don't fail the entire process, just skip transliteration
            
            # Generate translation if requested (from original SRT, not video)
            if enable_translation:
                try:
                    logger.info("Generating English translation from original SRT text...")
                    
                    # Add longer delay before translation to avoid rate limiting
                    # since we've already made 2 API calls (original + transliteration)
                    import time
                    logger.info("Waiting 5 seconds before translation to avoid rate limiting...")
                    time.sleep(5)
                    
                    translation_prompt = self._create_translation_prompt(language_instruction, fixed_srt_content)
                    
                    translation_result = await loop.run_in_executor(
                        None,
                        self._generate_translation,  # Text-only processing with retries
                        translation_prompt
                    )
                    
                    translation_srt_path = self.config.OUTPUT_DIR / f"{show_name}_{episode_number}_english.srt"
                    translation_srt_content = self._parse_gemini_response_to_srt(translation_result)
                    fixed_translation_content = self._fix_srt_timestamps(translation_srt_content)
                    
                    with open(translation_srt_path, 'w', encoding='utf-8') as f:
                        f.write(fixed_translation_content)
                    
                    results['translated'] = str(translation_srt_path)
                    logger.info(f"English translation saved: {translation_srt_path}")
                    
                except Exception as e:
                    logger.error(f"Translation failed: {str(e)}")
                    logger.info("Continuing without translation...")
                    # Don't fail the entire process, just skip translation
            
            logger.info(f"All transcription tasks completed for session {session_id}")
            return results
            
        except Exception as e:
            logger.error(f"Error during Gemini transcription: {str(e)}")
            raise e
    
    def _fix_srt_timestamps(self, srt_content: str) -> str:
        """
        Fix malformed timestamps in SRT content.
        
        Fixes timestamps like "02:03,637" to "00:02:03,637" (adds missing hours component).
        
        Args:
            srt_content: Original SRT content
            
        Returns:
            SRT content with fixed timestamps
        """
        lines = srt_content.split('\n')
        fixed_lines = []
        lines_corrected = 0
        
        for line in lines:
            # A timestamp line is easily identified by the "-->" separator
            if "-->" in line:
                # Split the line into start and end time components
                parts = line.split("-->")
                if len(parts) == 2:
                    start_time = parts[0].strip()
                    end_time = parts[1].strip()
                    
                    # Fix start time if it has only one colon (MM:SS,ms)
                    if start_time.count(":") == 1:
                        start_time = "00:" + start_time
                        lines_corrected += 1
                    
                    # Fix end time if it has only one colon (MM:SS,ms)
                    if end_time.count(":") == 1:
                        end_time = "00:" + end_time
                        lines_corrected += 1
                    
                    # Reconstruct the timestamp line
                    fixed_line = f"{start_time} --> {end_time}"
                    fixed_lines.append(fixed_line)
                else:
                    # If splitting didn't work as expected, keep original
                    fixed_lines.append(line)
            else:
                # Not a timestamp line, keep as is
                fixed_lines.append(line)
        
        if lines_corrected > 0:
            logger.info(f"Fixed {lines_corrected} malformed timestamps in SRT content")
        
        return '\n'.join(fixed_lines)
    
    def _get_language_instruction(self, language: str) -> str:
        """Get language-specific instruction for Gemini."""
        language_map = {
            "auto": "auto-detect the language",
            "en": "English",
            "te": "Telugu (తెలుగు)",
            "hi": "Hindi (हिन्दी)",
            "ta": "Tamil (தமிழ்)",
            "bn": "Bengali (বাংলা)",
            "gu": "Gujarati (ગુજરાતી)",
            "kn": "Kannada (ಕನ್ನಡ)",
            "ml": "Malayalam (മലയാളം)",
            "mr": "Marathi (मराठी)",
            "pa": "Punjabi (ਪੰਜਾਬੀ)",
            "ur": "Urdu (اردو)",
            "es": "Spanish",
            "fr": "French",
            "de": "German",
            "it": "Italian",
            "pt": "Portuguese",
            "ru": "Russian",
            "ja": "Japanese",
            "ko": "Korean",
            "zh": "Chinese",
            "ar": "Arabic",
            "tr": "Turkish",
            "pl": "Polish",
            "nl": "Dutch",
            "sv": "Swedish",
            "da": "Danish",
            "no": "Norwegian",
            "fi": "Finnish"
        }
        
        return language_map.get(language, "auto-detect the language")
    
    def _create_transcription_prompt(self, language_instruction: str) -> str:
        """Create comprehensive prompt for Gemini transcription."""
        return f"""
Please transcribe the audio from this video and provide the output in SRT (SubRip) subtitle format.

Requirements:
1. Language: {language_instruction}
2. Format: Standard SRT format with sequence numbers, timestamps, and text
3. Timestamps: Use the format HH:MM:SS,mmm --> HH:MM:SS,mmm (use commas for milliseconds)
4. Accuracy: Transcribe exactly what is spoken, including natural speech patterns
5. Segmentation: Break into logical segments (typically 2-6 seconds each for readability). Ensure each segment does not exceed 6 seconds.
6. Speaker changes: If multiple speakers, maintain continuity in the transcript
7. Quality: Ensure clean, readable text without extra formatting or explanations


SRT Format Example:
1
00:00:00,000 --> 00:00:03,500
First line of dialogue

2
00:00:03,500 --> 00:00:07,200
Second line of dialogue

3
00:00:07,200 --> 00:00:10,800
Third line of dialogue

Important: 
- Provide ONLY the SRT format output
- No additional explanations, formatting, or markdown
- Use proper SRT timestamp format with commas (not periods)
- Number each subtitle segment sequentially
- Ensure timestamps are accurate and don't overlap
- Be careful when preparing the first subtitle, timestamps are properly included as e.g 00:00:00,000 --> 00:00:03,500
"""
    
    def _create_transliteration_from_srt_prompt(self, language_instruction: str, original_srt: str) -> str:
        """Create prompt for transliterating existing SRT content."""
        return f"""
Please convert the following SRT subtitle file from {language_instruction} script to transliterated format using English/Latin letters.

Requirements:
1. Source: {language_instruction} subtitles in native script
2. Output: Same content but transliterated to English/Latin letters
3. Format: Maintain exact SRT timing and structure
4. Accuracy: Transliterate exactly what is written, maintaining pronunciation
5. Style: Use standard transliteration conventions (e.g., for Telugu: "namaskaram" not "namaskaraM")
6. Preserve: Keep all timestamps exactly the same

Example for Telugu:
Input: "నమస్కారం, ఎలా ఉన్నారు?"
Output: "Namaskaram, ela unnaru?"

Original SRT Content:
{original_srt}

Important: 
- Provide ONLY the transliterated SRT format output
- Maintain exact same timestamp structure and numbering
- No additional explanations or notes
- Make it readable for people who understand the language but prefer Latin script
"""
    
    def _create_translation_prompt(self, language_instruction: str, original_srt: str) -> str:
        """Create prompt for translating SRT to English."""
        # Check if the original SRT content is very long
        srt_length = len(original_srt)
        if srt_length > 10000:  # If SRT is very long, truncate the instructions
            return f"""
Translate the following SRT subtitle file from {language_instruction} to English.

Requirements:
- Maintain exact SRT timing and structure  
- Natural English translation
- Preserve cultural context when appropriate
- Keep subtitle length readable

Original SRT Content:
{original_srt}

Output only the translated SRT format.
"""
        else:
            return f"""
Please translate the following SRT subtitle file from {language_instruction} to English while preserving cultural context and nuances.

Requirements:
1. Source: {language_instruction} subtitles
2. Target: English translation
3. Format: Maintain exact SRT timing and structure
4. Cultural Preservation: Retain cultural references, idioms, and context-specific meanings
5. Natural Flow: Ensure English sounds natural while preserving original intent
6. Nuance: Maintain emotional tone, formality level, and speaking style

Translation Guidelines:
- Preserve respectful language (Sir/Madam equivalents)
- Maintain cultural greetings and expressions when meaningful
- Adapt idioms to English equivalents that convey similar meaning
- Keep proper nouns and cultural terms when appropriate
- Maintain the speaker's tone (formal, casual, emotional, etc.)

Original SRT Content:
{original_srt}

Important: 
- Provide ONLY the translated SRT format output
- Maintain exact same timestamp structure
- No additional explanations or notes
- Focus on natural, contextually appropriate English
"""
    
    def _transcribe_youtube_with_gemini(self, youtube_url: str, prompt: str) -> str:
        """
        Perform YouTube video transcription using Gemini via REST API.
        
        Args:
            youtube_url: YouTube video URL
            prompt: Transcription prompt
            
        Returns:
            Gemini transcription result
        """
        try:
            logger.info(f"Processing YouTube URL with Gemini: {youtube_url}")
            
            # Use the correct REST API endpoint for Google AI
            import requests
            import os
            
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise Exception("GEMINI_API_KEY not configured")
            
            # Prepare the REST API request for Google AI (not Vertex AI)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent?key={api_key}"
            headers = {
                "Content-Type": "application/json"
            }
            
            # Prepare the request payload with correct structure
            payload = {
                "contents": [{
                    "role": "user",
                    "parts": [
                        {
                            "fileData": {
                                "fileUri": youtube_url,
                                "mimeType": "video/mp4"
                            }
                        },
                        {
                            "text": prompt
                        }
                    ]
                }],
                "generationConfig": {
                    "maxOutputTokens": 8192,
                    "temperature": 0.1
                }
            }
            
            logger.info("Sending request to Gemini REST API...")
            
            # Send the request
            response = requests.post(url, headers=headers, json=payload, timeout=900)
            
            if response.status_code != 200:
                error_details = response.text
                logger.error(f"Gemini API error {response.status_code}: {error_details}")
                
                # Check if it's the unsupported file URI issue
                if "Invalid or unsupported file uri" in error_details.lower() or "fileuri" in error_details.lower():
                    raise Exception(f"YouTube URL processing not supported. The Gemini API currently only supports files uploaded via Google AI File Manager, not direct YouTube URLs. Please try uploading the video file directly instead.")
                
                raise Exception(f"Gemini API error {response.status_code}: {error_details}")
            
            # Parse the response
            response_data = response.json()
            
            if not response_data.get("candidates"):
                raise Exception("No candidates in Gemini response")
            
            candidate = response_data["candidates"][0]
            if not candidate.get("content", {}).get("parts"):
                raise Exception("No content parts in Gemini response")
            
            # Extract the text from the response
            text_parts = []
            for part in candidate["content"]["parts"]:
                if "text" in part:
                    text_parts.append(part["text"])
            
            if not text_parts:
                raise Exception("No text content in Gemini response")
            
            result_text = "".join(text_parts)
            
            logger.info("Gemini YouTube transcription completed successfully")
            return result_text
            
        except Exception as e:
            logger.error(f"Gemini YouTube transcription failed: {str(e)}")
            raise e
    
    def _transcribe_with_gemini(self, video_path: str, prompt: str) -> str:
        """
        Perform the actual transcription using Gemini.
        
        Args:
            video_path: Path to the video file
            prompt: Transcription prompt
            
        Returns:
            Gemini transcription result
        """
        try:
            logger.info("Uploading video to Gemini...")
            
            # Try the newer API first, fallback to older if needed
            try:
                # New API method (google-generativeai >= 0.4.0)
                video_file = genai.upload_file(path=video_path)
                logger.info(f"Video uploaded successfully. File name: {video_file.name}")
                use_new_api = True
            except AttributeError:
                # Fallback for older API versions
                logger.info("Using fallback method for older API version...")
                import mimetypes
                
                # Read video file
                with open(video_path, 'rb') as f:
                    video_data = f.read()
                
                # Create video part for older API
                video_part = {
                    "mime_type": "video/mp4",
                    "data": video_data
                }
                use_new_api = False
            
            if use_new_api:
                # Wait for processing to complete (new API)
                max_wait_time = 300  # 5 minutes max wait
                start_time = time.time()
                
                while video_file.state.name == "PROCESSING":
                    if time.time() - start_time > max_wait_time:
                        raise Exception("Video processing timed out")
                    
                    logger.info("Video processing...")
                    time.sleep(3)
                    video_file = genai.get_file(video_file.name)
                
                if video_file.state.name == "FAILED":
                    raise Exception("Video processing failed")
                
                logger.info("Video processed successfully. Starting transcription...")
                
                # Generate transcription with timeout
                try:
                    response = self.model.generate_content(
                        [video_file, prompt],
                        generation_config=genai.types.GenerationConfig(
                            max_output_tokens=8192,  # Increase for longer videos
                            temperature=0.1,  # More deterministic
                        )
                    )
                except Exception as e:
                    logger.error(f"Transcription generation failed: {str(e)}")
                    # Clean up and raise
                    try:
                        genai.delete_file(video_file.name)
                    except:
                        pass
                    raise e
                
                # Clean up uploaded file
                try:
                    genai.delete_file(video_file.name)
                    logger.info("Uploaded file cleaned up")
                except Exception as e:
                    logger.warning(f"Failed to delete uploaded file: {e}")
                    
            else:
                # Use older API method (direct video data)
                logger.info("Starting transcription with video data...")
                response = self.model.generate_content([video_part, prompt])
            
            if not response.text:
                raise Exception("No transcription response from Gemini")
            
            logger.info("Gemini transcription completed successfully")
            return response.text
            
        except Exception as e:
            logger.error(f"Gemini transcription failed: {str(e)}")
            raise e
    
    def _generate_translation(self, prompt: str, max_retries: int = 4) -> str:
        """Generate translation using Gemini (text-only, no video needed)."""
        import time
        
        for attempt in range(max_retries):
            try:
                logger.info(f"Generating translation/transliteration... (attempt {attempt + 1}/{max_retries})")
                
                # Add delay between requests to avoid rate limiting
                if attempt > 0:
                    delay = min(10, 3 * (2 ** attempt))  # Cap at 10 seconds: 6, 10, 10
                    logger.info(f"Waiting {delay} seconds before retry...")
                    time.sleep(delay)
                
                response = self.model.generate_content(
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        max_output_tokens=8192,
                        temperature=0.1,
                    )
                )
                
                if not response.text:
                    raise Exception("No translation response from Gemini")
                
                logger.info("Translation/transliteration completed successfully")
                return response.text
                
            except Exception as e:
                error_message = str(e)
                logger.error(f"Translation/transliteration attempt {attempt + 1} failed: {error_message}")
                
                # Check if it's a rate limiting or temporary error
                if "500" in error_message or "internal error" in error_message.lower() or "quota" in error_message.lower():
                    if attempt < max_retries - 1:
                        logger.info(f"Retrying due to temporary error...")
                        logger.info(f"Error message: {error_message}")
                        continue
                    else:
                        logger.error(f"All translation attempts failed. Skipping translation/transliteration.")
                        # Return a placeholder instead of failing completely
                        return "Translation/transliteration failed due to temporary API issues. Please try again later."
                else:
                    # For other errors, don't retry
                    raise e
        
        # This shouldn't be reached, but just in case
        raise Exception("Translation failed after all retries")
    
    def _parse_gemini_response_to_srt(self, response_text: str) -> str:
        """
        Parse Gemini response and ensure proper SRT formatting.
        
        Args:
            response_text: Raw response from Gemini
            
        Returns:
            Properly formatted SRT content
        """
        try:
            # Clean up the response
            srt_content = response_text.strip()
            
            # Remove any markdown formatting that might be present
            srt_content = srt_content.replace('```', '').replace('```srt', '')
            
            # Validate SRT format
            if not self._validate_srt_format(srt_content):
                logger.warning("Response doesn't match SRT format, attempting to fix...")
                srt_content = self._fix_srt_format(srt_content)
            
            return srt_content
            
        except Exception as e:
            logger.error(f"Error parsing Gemini response: {str(e)}")
            raise e
    
    def _validate_srt_format(self, content: str) -> bool:
        """Validate if content is in proper SRT format."""
        lines = [line.strip() for line in content.split('\n') if line.strip()]
        
        if len(lines) < 3:
            return False
        
        # Check pattern: number, timestamp, text
        i = 0
        while i < len(lines):
            # Check if current line is a number
            try:
                int(lines[i])
            except (ValueError, IndexError):
                return False
            
            # Check if next line has timestamp
            if i + 1 >= len(lines) or '-->' not in lines[i + 1]:
                return False
            
            # Skip to next subtitle (find next number)
            i += 2
            while i < len(lines) and not lines[i].isdigit():
                i += 1
        
        return True
    
    def _fix_srt_format(self, content: str) -> str:
        """Attempt to fix SRT formatting if response is malformed."""
        try:
            # Split into segments based on timestamps
            import re
            
            # Find all timestamp patterns
            timestamp_pattern = r'(\d{1,2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{3})'
            
            # Split content by timestamps to get segments
            segments = re.split(timestamp_pattern, content)
            
            if len(segments) < 4:  # No proper timestamps found
                # Create a simple SRT with the entire content
                return f"1\n00:00:00,000 --> 00:00:10,000\n{content.strip()}\n"
            
            # Reconstruct SRT format
            fixed_srt = []
            subtitle_num = 1
            
            i = 1
            while i < len(segments) - 2:
                start_time = segments[i].replace('.', ',')  # Ensure comma for milliseconds
                end_time = segments[i + 1].replace('.', ',')
                text = segments[i + 2].strip()
                
                # Clean text - remove extra whitespace and newlines
                text = re.sub(r'\s+', ' ', text).strip()
                
                if text and text != '\n':
                    fixed_srt.append(str(subtitle_num))
                    fixed_srt.append(f"{start_time} --> {end_time}")
                    fixed_srt.append(text)
                    fixed_srt.append("")
                    subtitle_num += 1
                
                i += 3
            
            if fixed_srt:
                return '\n'.join(fixed_srt)
            else:
                # Fallback: create basic SRT
                return f"1\n00:00:00,000 --> 00:00:10,000\n{content.strip()}\n"
            
        except Exception as e:
            logger.error(f"Error fixing SRT format: {str(e)}")
            # Return basic SRT as fallback
            return f"1\n00:00:00,000 --> 00:00:10,000\n{content.strip()}\n"
    
    async def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """
        Get information about the video file.
        
        Args:
            video_path: Path to the video file
            
        Returns:
            Dictionary with video information
        """
        try:
            import subprocess
            
            # Use ffprobe to get video info
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', '-show_streams', video_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                info = json.loads(result.stdout)
                
                # Extract relevant information
                video_info = {
                    "duration": float(info.get("format", {}).get("duration", 0)),
                    "size": int(info.get("format", {}).get("size", 0)),
                    "bitrate": int(info.get("format", {}).get("bit_rate", 0)),
                }
                
                # Find video stream
                for stream in info.get("streams", []):
                    if stream.get("codec_type") == "video":
                        video_info.update({
                            "width": stream.get("width", 0),
                            "height": stream.get("height", 0),
                            "fps": eval(stream.get("r_frame_rate", "0/1")) if stream.get("r_frame_rate") != "0/0" else 0
                        })
                        break
                
                return video_info
            
            return {}
            
        except Exception as e:
            logger.warning(f"Could not get video info: {str(e)}")
            return {}
    
    def estimate_cost(self, video_duration_minutes: float) -> float:
        """
        Estimate processing cost for video.
        
        Args:
            video_duration_minutes: Video duration in minutes
            
        Returns:
            Estimated cost in USD
        """
        # Gemini 2.5 Pro pricing: approximately $0.075 per minute
        return video_duration_minutes * 0.075

