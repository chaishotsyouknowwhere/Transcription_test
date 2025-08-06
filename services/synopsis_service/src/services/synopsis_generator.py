# This is your complete SynopsisService class with modified imports

import asyncio
import logging
from pathlib import Path
import google.generativeai as genai
from typing import Optional, Dict, Any, List
import datetime
import os
import json
import time
import re
import sys
from os import getenv
from dotenv import load_dotenv 
load_dotenv()

# Add shared modules to path
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from shared.config.settings import Config

logger = logging.getLogger(__name__)

class SynopsisService:
    """Service for generating video synopsis using Google Gemini."""
    
    def __init__(self):
        self.config = Config()
        self.model = None
        self.api_key_configured = False
        self._setup_gemini()
    
    def _setup_gemini(self):
        """Setup Gemini API."""
        try:
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                logger.warning("GEMINI_API_KEY environment variable not set. Service will not be functional.")
                self.api_key_configured = False
                return
            
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-2.5-pro')
            self.api_key_configured = True
            logger.info("Gemini 2.5 Pro model configured for synopsis generation")
            
        except Exception as e:
            logger.error(f"Failed to setup Gemini for synopsis: {str(e)}")
            self.api_key_configured = False

    async def generate_episode_synopsis(
        self, 
        youtube_url: str, 
        episode_number: int,
        show_name: str,
        session_id: str
    ) -> str:
        """
        Generate synopsis for a single episode from YouTube URL.
        
        Args:
            youtube_url: YouTube video URL
            episode_number: Episode number for this video
            show_name: Name of the show
            session_id: Unique session identifier
        
        Returns:
            Generated synopsis text
        """
        try:
            # Check if API key is configured
            if not self.api_key_configured:
                raise Exception("Gemini API key is not configured. Please set GEMINI_API_KEY environment variable.")
            
            logger.info(f"Starting synopsis generation for episode {episode_number}: {youtube_url}")
            
            # Create synopsis prompt
            synopsis_prompt = self._create_synopsis_prompt(show_name, episode_number)
            
            # Run synopsis generation in thread pool with timeout
            loop = asyncio.get_event_loop()
            
            # Set timeout for synopsis generation (usually faster than transcription)
            timeout_seconds = 600  # 10 minutes for synopsis
            
            try:
                logger.info(f"Starting synopsis generation with {timeout_seconds}s timeout")
                synopsis_result = await asyncio.wait_for(
                    loop.run_in_executor(
                        None, 
                        self._generate_synopsis_with_gemini, 
                        youtube_url, 
                        synopsis_prompt
                    ),
                    timeout=timeout_seconds
                )
            except asyncio.TimeoutError:
                logger.error(f"Synopsis generation timed out after {timeout_seconds} seconds")
                raise Exception(f"Synopsis generation timed out after {timeout_seconds} seconds.")
            
            # Clean and validate synopsis
            clean_synopsis = self._clean_synopsis_text(synopsis_result)
            
            # Save episode synopsis to file
            synopsis_file_path = self.config.OUTPUT_DIR / f"{show_name}_{episode_number}_synopsis.txt"
            
            with open(synopsis_file_path, 'w', encoding='utf-8') as f:
                f.write(f"Episode {episode_number} Synopsis - {show_name}\n")
                f.write("=" * 50 + "\n\n")
                f.write(clean_synopsis)
            
            logger.info(f"Episode {episode_number} synopsis saved: {synopsis_file_path}")
            return clean_synopsis
            
        except Exception as e:
            logger.error(f"Error during episode {episode_number} synopsis generation: {str(e)}")
            raise e
    
    async def generate_show_summary(
        self,
        episode_synopses: List[Dict],
        show_name: str,
        session_id: str
    ) -> str:
        """
        Generate overall show summary from individual episode synopses.
        
        Args:
            episode_synopses: List of dicts with episode_number and synopsis
            show_name: Name of the show
            session_id: Unique session identifier
        
        Returns:
            Generated show summary text
        """
        try:
            logger.info(f"Starting show summary generation for {show_name}")
            
            # Create show summary prompt with all episode synopses
            summary_prompt = self._create_show_summary_prompt(show_name, episode_synopses)
            
            # Run summary generation
            loop = asyncio.get_event_loop()
            timeout_seconds = 300  # 5 minutes for show summary
            
            try:
                logger.info(f"Starting show summary generation with {timeout_seconds}s timeout")
                summary_result = await asyncio.wait_for(
                    loop.run_in_executor(
                        None,
                        self._generate_text_with_gemini,
                        summary_prompt
                    ),
                    timeout=timeout_seconds
                )
            except asyncio.TimeoutError:
                logger.error(f"Show summary generation timed out after {timeout_seconds} seconds")
                raise Exception(f"Show summary generation timed out after {timeout_seconds} seconds.")
            
            # Clean and validate summary
            clean_summary = self._clean_synopsis_text(summary_result)
            
            # Save show summary to file
            summary_file_path = self.config.OUTPUT_DIR / f"{show_name}_full_synopsis.txt"
            
            with open(summary_file_path, 'w', encoding='utf-8') as f:
                f.write(f"Full Show Synopsis - {show_name}\n")
                f.write("=" * 50 + "\n\n")
                f.write(clean_summary)
                f.write("\n\n" + "=" * 50 + "\n")
                f.write(f"Based on {len(episode_synopses)} episodes\n")
                f.write(f"Generated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            
            logger.info(f"Show summary saved: {summary_file_path}")
            return clean_summary
            
        except Exception as e:
            logger.error(f"Error during show summary generation: {str(e)}")
            raise e
    
    def _create_synopsis_prompt(self, show_name: str, episode_number: int) -> str:
        """Create prompt for episode synopsis generation."""
        return f"""
Please watch this video and provide a comprehensive synopsis/summary of the episode.

**Show Information:**
- Show Name: {show_name}
- Episode Number: {episode_number}

**Synopsis Requirements:**
1. **Content Summary**: Provide a detailed summary of what happens in this episode (in 2 lines)
2. **Key Events**: Highlight the main events, plot developments, or key moments
3. **Characters**: Mention the main characters involved and their roles in this episode
4. **Themes**: Identify any important themes or messages conveyed
5. **Episode Impact**: How this episode contributes to the overall show/series

**Format Guidelines:**
- Write in clear, engaging prose
- Use present tense
- Keep it informative but engaging
- Length: 2 lines
- Focus on the actual content and events, not technical aspects

**Important:** 
- Provide ONLY the synopsis content
- Do not include any meta-commentary about the video quality, audio, or technical aspects
- Focus on the story, content, and substance of the episode
- Write as if summarizing for someone who hasn't watched the episode

Begin the synopsis:
"""
    
    def _create_show_summary_prompt(self, show_name: str, episode_synopses: List[Dict]) -> str:
        """Create prompt for overall show summary."""
        
        # Compile all episode synopses
        episodes_text = ""
        for ep_data in episode_synopses:
            episodes_text += f"\n--- Episode {ep_data['episode_number']} ---\n"
            episodes_text += ep_data['synopsis']
            episodes_text += "\n"
        
        return f"""
Based on the individual episode synopses provided below, please create a comprehensive summary of the entire show "{show_name}".

**Episode Synopses:**
{episodes_text}

**Show Summary Requirements:**
1. **Overall Narrative**: Describe the overarching story/theme of the show across all episodes
2. **Character Development**: How do the main characters evolve throughout the series
3. **Key Themes**: What are the central themes, messages, or topics explored
4. **Story Arc**: Describe the progression and flow of the content across episodes
5. **Show Impact**: What makes this show unique or noteworthy
6. **Target Audience**: Who would benefit from or enjoy this show

**Format Guidelines:**
- Write as a cohesive summary, not episode-by-episode breakdown
- Use present tense when describing the show's characteristics
- Length: Approximately 2-3 lines.
- Make it engaging and informative for potential viewers
- Focus on the bigger picture and overall value

**Important:**
- Synthesize information from all episodes into a unified summary
- Don't just list episode summaries - create a holistic view
- Highlight what makes the show compelling as a whole
- Write for someone considering whether to watch the entire series

Provide ONLY the show summary content:
"""
    
    def _generate_synopsis_with_gemini(self, youtube_url: str, prompt: str) -> str:
        """
        Perform synopsis generation using Gemini via REST API.
        
        Args:
            youtube_url: YouTube video URL
            prompt: Synopsis generation prompt
            
        Returns:
            Gemini synopsis result
        """
        try:
            logger.info(f"Generating synopsis for YouTube URL: {youtube_url}")
            
            # Use the REST API endpoint for Google AI
            import requests
            import os
            
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise Exception("GEMINI_API_KEY not configured")
            
            # Prepare the REST API request
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent?key={api_key}"
            headers = {
                "Content-Type": "application/json"
            }
            
            # Prepare the request payload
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
                    "maxOutputTokens": 2048,  # Shorter for synopsis
                    "temperature": 0.3  # Slightly more creative for synopsis
                }
            }
            
            logger.info("Sending synopsis request to Gemini REST API...")
            
            # Send the request
            response = requests.post(url, headers=headers, json=payload, timeout=600)
            
            if response.status_code != 200:
                error_details = response.text
                logger.error(f"Gemini API error {response.status_code}: {error_details}")
                
                # Check if it's the unsupported file URI issue
                if "Invalid or unsupported file uri" in error_details.lower() or "fileuri" in error_details.lower():
                    raise Exception(f"YouTube URL processing not supported. The Gemini API currently only supports files uploaded via Google AI File Manager, not direct YouTube URLs.")
                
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
            
            logger.info("Gemini synopsis generation completed successfully")
            return result_text
            
        except Exception as e:
            logger.error(f"Gemini synopsis generation failed: {str(e)}")
            raise e
    
    def _generate_text_with_gemini(self, prompt: str, max_retries: int = 3) -> str:
        """Generate text using Gemini (text-only, no video needed)."""
        import time
        
        for attempt in range(max_retries):
            try:
                logger.info(f"Generating text... (attempt {attempt + 1}/{max_retries})")
                
                # Add delay between requests to avoid rate limiting
                if attempt > 0:
                    delay = min(10, 3 * (2 ** attempt))
                    logger.info(f"Waiting {delay} seconds before retry...")
                    time.sleep(delay)
                
                response = self.model.generate_content(
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        max_output_tokens=2048,
                        temperature=0.3,
                    )
                )
                
                if not response.text:
                    raise Exception("No text response from Gemini")
                
                logger.info("Text generation completed successfully")
                return response.text
                
            except Exception as e:
                error_message = str(e)
                logger.error(f"Text generation attempt {attempt + 1} failed: {error_message}")
                
                # Check if it's a rate limiting or temporary error
                if "500" in error_message or "internal error" in error_message.lower() or "quota" in error_message.lower():
                    if attempt < max_retries - 1:
                        logger.info(f"Retrying due to temporary error...")
                        continue
                    else:
                        logger.error(f"All text generation attempts failed.")
                        raise Exception("Text generation failed due to temporary API issues. Please try again later.")
                else:
                    # For other errors, don't retry
                    raise e
        
        # This shouldn't be reached, but just in case
        raise Exception("Text generation failed after all retries")
    
    def _clean_synopsis_text(self, text: str) -> str:
        """Clean and format synopsis text."""
        try:
            # Remove any markdown formatting
            clean_text = text.strip()
            clean_text = clean_text.replace('```', '').replace('**', '')
            
            # Remove any meta instructions that might have leaked through
            lines = clean_text.split('\n')
            filtered_lines = []
            
            for line in lines:
                line = line.strip()
                # Skip lines that look like instructions or meta-commentary
                if (line.lower().startswith('synopsis:') or 
                    line.lower().startswith('summary:') or
                    line.lower().startswith('note:') or
                    line.lower().startswith('important:') or
                    '**' in line):
                    continue
                if line:  # Keep non-empty lines
                    filtered_lines.append(line)
            
            # Join lines back with proper spacing
            result = '\n\n'.join(filtered_lines)
            
            # Ensure it's not too short or just meta-text
            if len(result.strip()) < 100:
                logger.warning("Synopsis appears too short, using original text")
                return text.strip()
            
            return result
            
        except Exception as e:
            logger.error(f"Error cleaning synopsis text: {str(e)}")
            return text.strip()
    
    def estimate_cost(self, video_count: int) -> float:
        """
        Estimate processing cost for synopsis generation.
        
        Args:
            video_count: Number of videos to process
            
        Returns:
            Estimated cost in USD
        """
        # Synopsis generation: approximately $0.05 per video (less than full transcription)
        episode_cost = video_count * 0.05
        summary_cost = 0.02  # Small cost for final summary generation
        return episode_cost + summary_cost