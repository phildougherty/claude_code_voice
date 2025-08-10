#!/usr/bin/env python3
"""
Claude Code hook for voice output
This hook captures Claude's output and sends it to TTS
"""
import sys
import os
import requests
import json
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    filename='/tmp/claude_voice_hook.log'
)
logger = logging.getLogger(__name__)

# TTS configuration
TTS_URL = os.environ.get("TTS_URL", "http://100.82.120.44:8000/v1/audio/speech")
TTS_VOICE = os.environ.get("TTS_VOICE", "af_bella")
TTS_MODEL = os.environ.get("TTS_MODEL", "tts-1-hd")

def send_to_tts(text):
    """Send text to TTS server"""
    try:
        # Skip certain patterns
        skip_patterns = ["```", "---", "###", ">>>", "[", "]"]
        if any(pattern in text for pattern in skip_patterns):
            logger.debug(f"Skipping TTS for: {text[:50]}")
            return
        
        payload = {
            "model": TTS_MODEL,
            "voice": TTS_VOICE,
            "input": text
        }
        
        response = requests.post(TTS_URL, json=payload, timeout=10)
        
        if response.status_code == 200:
            logger.info(f"Sent to TTS: {text[:50]}...")
        else:
            logger.error(f"TTS error: {response.status_code}")
            
    except Exception as e:
        logger.error(f"TTS exception: {e}")

def main():
    """Main hook handler"""
    # Read input from stdin
    input_text = sys.stdin.read()
    
    # Log the event
    logger.info(f"Hook triggered with {len(input_text)} chars")
    
    # Process text for TTS
    if input_text.strip():
        # Split into sentences for better TTS
        import re
        sentences = re.split(r'[.!?]+', input_text)
        
        for sentence in sentences:
            sentence = sentence.strip()
            if sentence and len(sentence) > 5:  # Skip very short fragments
                send_to_tts(sentence)
    
    # Pass through the original text
    sys.stdout.write(input_text)
    sys.stdout.flush()

if __name__ == "__main__":
    main()