#!/usr/bin/env python3
"""
Voice-enabled Claude Code wrapper
Usage: python main.py
"""
import os
import sys
import time
import logging
import argparse
import signal
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from claude_wrapper import ClaudeVoiceWrapper
from config.settings import WAKE_WORDS, WAKE_SOUND_FILE, LOG_LEVEL, LOG_FILE

# Set up logging
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class VoiceAssistant:
    """Main voice assistant controller"""
    
    def __init__(self):
        self.claude = ClaudeVoiceWrapper()
        self.running = False
        
    def start(self):
        """Start the voice assistant"""
        logger.info("Starting Claude Voice Assistant")
        
        # Start Claude subprocess
        if not self.claude.start():
            logger.error("Failed to start Claude")
            return False
        
        self.running = True
        logger.info(f"Voice assistant ready. Wake words: {WAKE_WORDS}")
        
        # For now, just read from stdin and send to Claude
        # Full voice integration will be added next
        self.run_text_mode()
        
        return True
    
    def run_text_mode(self):
        """Run in text mode for testing"""
        print("\n🎤 Claude Voice Assistant (Text Mode)")
        print(f"Type your commands (or 'exit' to quit)")
        print("-" * 40)
        
        try:
            while self.running:
                # Get user input
                try:
                    user_input = input("\nYou: ").strip()
                except EOFError:
                    break
                
                if user_input.lower() in ['exit', 'quit', 'bye']:
                    break
                
                if user_input:
                    # Send to Claude
                    self.claude.send_command(user_input)
                    
                    # Wait for and display output
                    print("Claude: ", end="", flush=True)
                    empty_count = 0
                    while empty_count < 10:  # Wait for up to 1 second of silence
                        output = self.claude.get_output(timeout=0.1)
                        if output:
                            print(output)
                            empty_count = 0
                        else:
                            empty_count += 1
                    
        except KeyboardInterrupt:
            print("\n\nInterrupted by user")
        
        self.stop()
    
    def stop(self):
        """Stop the voice assistant"""
        logger.info("Stopping voice assistant")
        self.running = False
        self.claude.stop()
        logger.info("Voice assistant stopped")

def signal_handler(signum, frame):
    """Handle shutdown signals"""
    logger.info(f"Received signal {signum}")
    sys.exit(0)

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Claude Voice Assistant")
    parser.add_argument('--no-tts', action='store_true', help='Disable text-to-speech')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    args = parser.parse_args()
    
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Create and start assistant
    assistant = VoiceAssistant()
    
    if args.no_tts:
        assistant.claude.tts_enabled = False
        logger.info("TTS disabled")
    
    try:
        if not assistant.start():
            logger.error("Failed to start assistant")
            sys.exit(1)
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()