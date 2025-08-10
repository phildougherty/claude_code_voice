import random
import os
import time
import logging
import asyncio
from voice.tts import text_to_speech, play_audio

logger = logging.getLogger(__name__)

# Dynamic confirmation phrases grouped by context
CONFIRMATION_PHRASES = {
    "general": [
        "Sure, hold on",
        "OK, just a sec",
        "You got it, hang on", 
        "OK, on it",
        "OK, working on it",
        "Got it, one moment",
        "Sure thing, give me a sec",
        "Alright, working on that",
        "No problem, hold on",
        "Coming right up",
        "On it",
        "Let me check that",
        "Give me just a moment",
        "Working on that now",
        "Sure, let me handle that"
    ],
    "search": [
        "Let me search for that",
        "Looking that up now",
        "Searching for you",
        "Let me find that info",
        "Checking that for you",
        "On it, searching now",
        "Let me look that up",
        "Finding that information"
    ],
    "complex": [
        "OK, this might take a moment",
        "Sure, let me work on that",
        "Got it, processing now",
        "Alright, working through that",
        "OK, handling that request",
        "Sure, give me a moment to process",
        "Working on that complex request"
    ],
    "tools": [
        "Using my tools for that",
        "Let me use some tools to help",
        "Processing with my tools",
        "Running some tools for you",
        "Using my capabilities for that"
    ],
    "quick": [
        "Sure",
        "Got it",
        "On it",
        "Yep",
        "OK",
        "Coming up"
    ]
}

class ConfirmationAudio:
    def __init__(self):
        self.cache = {}
        self.cache_dir = "cache/confirmations"
        os.makedirs(self.cache_dir, exist_ok=True)
        self.last_phrase = None
        
    def get_confirmation_phrase(self, context="general", avoid_repeat=True):
        """Get a random confirmation phrase based on context"""
        phrases = CONFIRMATION_PHRASES.get(context, CONFIRMATION_PHRASES["general"])
        
        if avoid_repeat and self.last_phrase in phrases and len(phrases) > 1:
            available_phrases = [p for p in phrases if p != self.last_phrase]
        else:
            available_phrases = phrases
            
        phrase = random.choice(available_phrases)
        self.last_phrase = phrase
        return phrase
    
    def determine_context(self, transcription):
        """Determine the context based on the user's request"""
        transcription_lower = transcription.lower()
        
        # Search-related keywords
        if any(word in transcription_lower for word in [
            "search", "find", "look up", "google", "web", "internet", "latest", "current"
        ]):
            return "search"
            
        # Complex/time-consuming operations  
        elif any(word in transcription_lower for word in [
            "create", "generate", "write", "analyze", "process", "calculate", 
            "complex", "detailed", "comprehensive", "multiple", "several"
        ]):
            return "complex"
            
        # Tool-related operations
        elif any(word in transcription_lower for word in [
            "save", "store", "remember", "add to memory", "file", "document",
            "github", "repository", "database", "tools", "available"
        ]):
            return "tools"
            
        # Quick operations
        elif any(word in transcription_lower for word in [
            "what time", "weather", "quick", "simple", "tell me", "what is"
        ]) or len(transcription.strip()) < 20:
            return "quick"
            
        else:
            return "general"

    async def play_confirmation(self, transcription="", use_cache=True):
        """Play a confirmation audio based on the transcription context"""
        try:
            start_time = time.time()
            
            # Determine context and get phrase
            context = self.determine_context(transcription)
            phrase = self.get_confirmation_phrase(context)
            
            logger.info(f"Playing confirmation: '{phrase}' (context: {context})")
            
            # Check cache first
            cache_key = phrase.lower().replace(" ", "_").replace(",", "")
            cache_file = os.path.join(self.cache_dir, f"{cache_key}.wav")
            
            if use_cache and os.path.exists(cache_file):
                logger.debug(f"Using cached confirmation: {cache_file}")
                audio_file = cache_file
                should_cleanup = False
            else:
                # Generate new audio
                logger.debug(f"Generating confirmation audio for: '{phrase}'")
                audio_file = text_to_speech(phrase)
                should_cleanup = True
                
                # Cache it for future use
                if audio_file and use_cache:
                    try:
                        import shutil
                        shutil.copy2(audio_file, cache_file)
                        logger.debug(f"Cached confirmation audio: {cache_file}")
                    except Exception as cache_error:
                        logger.warning(f"Could not cache confirmation audio: {cache_error}")
            
            if audio_file and os.path.exists(audio_file):
                # Play the confirmation
                play_result = play_audio(audio_file)
                
                # Clean up ONLY if it's not a cached file AND the file still exists
                if should_cleanup and os.path.exists(audio_file):
                    try:
                        os.unlink(audio_file)
                        logger.debug(f"Cleaned up temporary confirmation audio: {audio_file}")
                    except Exception as cleanup_error:
                        # Don't log this as a warning since the file might already be cleaned up
                        logger.debug(f"Confirmation audio already cleaned up: {cleanup_error}")
                
                duration = time.time() - start_time
                logger.debug(f"Confirmation audio played in {duration:.2f}s")
                return play_result
            else:
                logger.warning("Could not generate confirmation audio")
                return False
                
        except Exception as e:
            logger.error(f"Error playing confirmation audio: {e}")
            return False
            
# Global instance
confirmation_audio = ConfirmationAudio()