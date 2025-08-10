import os
import tempfile
import threading
import subprocess
import requests
import logging
import time
import random
import shlex
import functools
import shutil
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import (
    TTS_URL, TTS_VOICE, TTS_MODEL, TTS_RANDOM_VOICE, 
    TTS_AVAILABLE_VOICES, INTERRUPT_ENABLED
)
from text_processing import normalize_text_for_tts, process_thinking_tags

logger = logging.getLogger(__name__)

# Global playback state
playback_in_progress = False
interrupt_playback = False

# Pre-seed audio players to try in priority order
AUDIO_PLAYERS = [
    ["mpg123", "-q"],
    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"],
    ["mpg321", "-q"],
    ["mplayer", "-really-quiet"],
    ["vlc", "--intf", "dummy", "--play-and-exit"],
    ["play"],
    ["aplay"]
]

# Cache detected audio players at module load
DETECTED_PLAYERS = []
for player_command in AUDIO_PLAYERS:
    executable = player_command[0]
    if shutil.which(executable):
        DETECTED_PLAYERS.append(player_command)
        
if not DETECTED_PLAYERS:
    logger.warning("No compatible audio players detected! Audio playback may fail")

# Optimized requests session with connection pooling
SESSION = requests.Session()
SESSION.headers.update({"Connection": "keep-alive"})

def get_random_voice():
    """Get a random voice from available options"""
    return random.choice(TTS_AVAILABLE_VOICES)

def handle_tts_errors(func):
    """Decorator to handle common TTS errors and retries"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        retries = 3
        backoff = 0.5  # seconds
        
        for attempt in range(1, retries + 1):
            try:
                return func(*args, **kwargs)
            except requests.exceptions.RequestException as e:
                logger.warning(f"TTS network error (attempt {attempt}/{retries}): {str(e)}")
                if attempt < retries:
                    time.sleep(backoff)
                    backoff *= 2
                else:
                    logger.error(f"TTS request failed after {retries} attempts")
                    return None
            except Exception as e:
                logger.error(f"Unexpected TTS error: {str(e)}")
                return None
    return wrapper

@handle_tts_errors
def text_to_speech(text):
    """
    Convert text to speech using TTS service with enhanced reliability
    Returns the path to generated audio file or None on failure
    """
    logger.info(f"Converting text to speech: {text[:80]}{'...' if len(text)>80 else ''}")
    
    # Preprocess text before TTS
    text = process_thinking_tags(text)
    text = normalize_text_for_tts(text)
    logger.debug(f"Normalized text: {text[:120]}{'...' if len(text)>120 else ''}")
    
    # Select voice ensuring valid choice
    voice = get_random_voice() if TTS_RANDOM_VOICE else TTS_VOICE
    if voice not in TTS_AVAILABLE_VOICES:
        logger.warning(f"Invalid voice '{voice}', using default")
        voice = "af_heart"  # Safe default
    
    payload = {"model": TTS_MODEL, "voice": voice, "input": text}
    logger.debug(f"Sending TTS request to {TTS_URL}")

    # Use persistent session for better performance
    response = SESSION.post(TTS_URL, json=payload, timeout=10)
    
    if response.status_code != 200:
        logger.error(f"TTS API error: {response.status_code} - {response.text[:200]}")
        return None
        
    if not response.content:
        logger.error("TTS returned empty audio content")
        return None
        
    # Create temporary audio file with proper extension
    temp_file = tempfile.NamedTemporaryFile(prefix="tts_", suffix=".mp3", delete=False)
    temp_path = temp_file.name
    try:
        temp_file.write(response.content)
        temp_file.close()
        logger.info(f"TTS audio saved to {temp_path}")
        return temp_path
    except Exception as e:
        logger.error(f"Error saving TTS audio: {str(e)}")
        try:
            os.unlink(temp_path)
        except:
            pass
        return None
    finally:
        temp_file.close()  # Ensure file is always closed

def play_audio(audio_file):
    """
    Play audio file with interrupt capability
    Returns True on success, False on failure, or "INTERRUPTED"
    """
    print("*** DEBUG: play_audio() called! ***")
    logger.info(f"Playing audio: {os.path.basename(audio_file)}")
    
    file_size = os.path.getsize(audio_file)
    if file_size < 1024:
        logger.error(f"Audio file too small: {file_size} bytes")
        return False

    # Set playback flags
    global playback_in_progress, interrupt_playback
    playback_in_progress = True
    interrupt_playback = False
    
    print(f"*** DEBUG: Set globals in play_audio - playback_in_progress={playback_in_progress}, interrupt_playback={interrupt_playback} ***")

    # Start interrupt thread HERE, after setting playback_in_progress=True
    # Interrupt handling removed for simplicity - can be added back if needed

    player_success = False
    result = None
    
    try:
        for player_cmd in DETECTED_PLAYERS:
            # Check for interrupt before trying each player
            if interrupt_playback:  # Use variable
                logger.info("Interrupt detected before audio playback started")
                result = "INTERRUPTED"
                break
                
            full_cmd = player_cmd + [audio_file]
            cmd_desc = " ".join(shlex.quote(part) for part in full_cmd)
            
            try:
                logger.debug(f"Attempting playback with: {cmd_desc}")
                process = subprocess.Popen(
                    full_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE
                )
                
                # Poll the process more frequently and check for interrupts
                while process.poll() is None:
                    if interrupt_playback:  # Use variable
                        logger.info("Interrupting playback due to interrupt signal")
                        process.terminate()
                        try:
                            process.wait(timeout=0.5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                        result = "INTERRUPTED"
                        break
                    time.sleep(0.02)  # Check every 20ms - very responsive

                if result == "INTERRUPTED":
                    player_success = True  # We successfully handled the interrupt
                    break
                    
                exit_code = process.wait()
                if exit_code == 0:
                    player_success = True
                    logger.debug(f"Playback successful with {player_cmd[0]}")
                    result = True
                    break
                else:
                    stderr = process.stderr.read().decode()[:200]
                    logger.warning(f"Player {player_cmd[0]} failed ({exit_code}): {stderr}")
                    
            except (OSError, subprocess.SubprocessError) as e:
                logger.warning(f"Error with player {player_cmd[0]}: {str(e)}")

        if not player_success and result != "INTERRUPTED":
            logger.error("All audio players failed")
            result = False
            
    except Exception as e:
        logger.error(f"Unexpected error during audio playbook: {e}")
        result = False
        
    finally:
        # Clean up interrupt detection - USE CONFIG.VARIABLE CONSISTENTLY
        playback_in_progress = False  # FIXED: use variable
        
        # Give interrupt thread time to clean up
        if interrupt_thread and interrupt_thread.is_alive():
            print("*** DEBUG: Waiting for interrupt thread to finish in play_audio() ***")
            logger.debug("Waiting for interrupt thread to finish...")
            interrupt_thread.join(timeout=1.0)  # Wait up to 1 second
            if interrupt_thread.is_alive():
                logger.warning("Interrupt thread did not finish cleanly")
        
        # Reset interrupt flag for next time
        interrupt_playback = False  # FIXED: use variable
            
        print(f"*** DEBUG: play_audio() cleanup complete - playback_in_progress={playback_in_progress}, result={result} ***")
        logger.debug(f"DEBUG: play_audio() cleanup complete - playback_in_progress={playback_in_progress}")

    return result