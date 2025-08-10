#!/usr/bin/env python3
"""
Claude subprocess wrapper for voice integration
"""
import subprocess
import threading
import queue
import logging
import time
import sys
import os
from typing import Optional
sys.path.append('..')
from config.settings import CLAUDE_COMMAND, CLAUDE_TIMEOUT
from tts import text_to_speech, play_audio

logger = logging.getLogger(__name__)

class ClaudeVoiceWrapper:
    """Wraps Claude CLI for voice interaction"""
    
    def __init__(self):
        self.claude_process = None
        self.output_queue = queue.Queue()
        self.error_queue = queue.Queue()
        self.is_running = False
        self.output_thread = None
        self.error_thread = None
        self.tts_enabled = True
        
    def start(self):
        """Start Claude subprocess"""
        try:
            logger.info(f"Starting Claude process: {CLAUDE_COMMAND}")
            self.claude_process = subprocess.Popen(
                [CLAUDE_COMMAND],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            self.is_running = True
            
            # Start output readers
            self.output_thread = threading.Thread(target=self._read_output, daemon=True)
            self.error_thread = threading.Thread(target=self._read_errors, daemon=True)
            self.output_thread.start()
            self.error_thread.start()
            
            logger.info("Claude process started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Claude: {e}")
            return False
    
    def _read_output(self):
        """Read stdout from Claude"""
        try:
            for line in iter(self.claude_process.stdout.readline, ''):
                if not self.is_running:
                    break
                if line:
                    line = line.rstrip()
                    logger.debug(f"Claude output: {line}")
                    self.output_queue.put(line)
                    
                    # Send to TTS if enabled
                    if self.tts_enabled and line.strip():
                        self._process_for_tts(line)
        except Exception as e:
            logger.error(f"Error reading Claude output: {e}")
    
    def _read_errors(self):
        """Read stderr from Claude"""
        try:
            for line in iter(self.claude_process.stderr.readline, ''):
                if not self.is_running:
                    break
                if line:
                    line = line.rstrip()
                    logger.warning(f"Claude stderr: {line}")
                    self.error_queue.put(line)
        except Exception as e:
            logger.error(f"Error reading Claude stderr: {e}")
    
    def _process_for_tts(self, text):
        """Process text for TTS output"""
        # Skip certain patterns that shouldn't be spoken
        skip_patterns = [
            "```",  # Code blocks
            "---",  # Separators
            "###",  # Headers
            ">>>"   # Prompts
        ]
        
        if any(pattern in text for pattern in skip_patterns):
            return
            
        # Send to TTS in a separate thread to avoid blocking
        tts_thread = threading.Thread(
            target=self._tts_worker,
            args=(text,),
            daemon=True
        )
        tts_thread.start()
    
    def _tts_worker(self, text):
        """Worker thread for TTS"""
        try:
            audio_file = text_to_speech(text)
            if audio_file:
                play_audio(audio_file)
                # Clean up temp file
                try:
                    os.unlink(audio_file)
                except:
                    pass
        except Exception as e:
            logger.error(f"TTS error: {e}")
    
    def send_command(self, command: str):
        """Send command to Claude"""
        if not self.is_running or not self.claude_process:
            logger.error("Claude process not running")
            return False
            
        try:
            logger.info(f"Sending to Claude: {command}")
            self.claude_process.stdin.write(command + '\n')
            self.claude_process.stdin.flush()
            return True
        except Exception as e:
            logger.error(f"Error sending command to Claude: {e}")
            return False
    
    def get_output(self, timeout: float = 0.1) -> Optional[str]:
        """Get output from queue"""
        try:
            return self.output_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def get_error(self, timeout: float = 0.1) -> Optional[str]:
        """Get error from queue"""
        try:
            return self.error_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def stop(self):
        """Stop Claude subprocess"""
        logger.info("Stopping Claude process")
        self.is_running = False
        
        if self.claude_process:
            try:
                # Send exit command
                self.claude_process.stdin.write('/exit\n')
                self.claude_process.stdin.flush()
                
                # Wait for graceful shutdown
                self.claude_process.wait(timeout=5)
            except:
                # Force kill if needed
                self.claude_process.terminate()
                time.sleep(1)
                if self.claude_process.poll() is None:
                    self.claude_process.kill()
            
            self.claude_process = None
        
        logger.info("Claude process stopped")
    
    def toggle_tts(self):
        """Toggle TTS on/off"""
        self.tts_enabled = not self.tts_enabled
        logger.info(f"TTS {'enabled' if self.tts_enabled else 'disabled'}")
        return self.tts_enabled