#!/usr/bin/env python3
import os
import json
import pyaudio
import logging
import threading
import subprocess
import time
from vosk import Model, KaldiRecognizer
import config 
from config import (
    WAKE_WORD, INTERRUPT_PHRASE, INTERRUPT_ENABLED,
    SAMPLE_RATE, FRAME_LENGTH
)

logger = logging.getLogger(__name__)

# Initialize global variables
model = None
recognizer = None
pa = None
audio_stream = None

# Global variables for interrupt detection
interrupt_stream = None
interrupt_recognizer = None
interrupt_detection_active = False

def setup_voice_detection():
    """Initialize voice detection components"""
    global model, recognizer, pa, audio_stream

    # Load Vosk model
    logger.info("Loading Vosk model from 'vosk-model-small-en-us-0.15'...")
    try:
        model_path = "vosk-model-small-en-us-0.15"
        if not os.path.exists(model_path):
            model_path_alt = os.path.join("/app", model_path)
            if os.path.exists(model_path_alt):
                model_path = model_path_alt
            else:
                logger.error(f"Vosk model directory not found at '{model_path}' or '{model_path_alt}'")
                raise FileNotFoundError(f"Vosk model directory not found: {model_path}")

        model = Model(model_path)
        recognizer = KaldiRecognizer(model, SAMPLE_RATE)
        recognizer.SetWords(True)
        logger.info("Vosk model loaded successfully!")
    except Exception as e:
        logger.error(f"Failed to load Vosk model: {e}", exc_info=True)
        raise

    # Initialize PyAudio
    logger.info("Initializing PyAudio...")
    try:
        pa = pyaudio.PyAudio()

        logger.info("--- PyAudio Device List ---")
        default_input_device_info = None
        try:
            default_input_device_info = pa.get_default_input_device_info()
            logger.info(f"Default Input Device: {default_input_device_info['name']}")
        except IOError:
            logger.warning("No default input device found")

        for i in range(pa.get_device_count()):
            dev_info = pa.get_device_info_by_index(i)
            host_api_info = pa.get_host_api_info_by_index(dev_info['hostApi'])
            logger.info(
                f"Device {i}: {dev_info['name']} "
                f"(API: {host_api_info['name']}), "
                f"In: {dev_info['maxInputChannels']}, "
                f"Out: {dev_info['maxOutputChannels']}, "
                f"SR: {dev_info['defaultSampleRate']}"
            )

        audio_stream = pa.open(
            rate=SAMPLE_RATE,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=FRAME_LENGTH
        )
        logger.info("PyAudio stream opened successfully")

    except Exception as e:
        logger.error(f"Failed to initialize PyAudio: {e}", exc_info=True)
        raise

    # Check for audio tools
    logger.info("Checking for audio tools...")
    try:
        subprocess.run(["which", "mpg123"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info("mpg123 is available")
    except subprocess.CalledProcessError:
        logger.warning("mpg123 not found")

    return audio_stream, recognizer, pa

def reset_recognizer():
    """Reset the Vosk recognizer"""
    global model, recognizer
    if model is None:
        logger.error("Vosk model not loaded. Cannot reset recognizer.")
        return None
    recognizer = KaldiRecognizer(model, SAMPLE_RATE)
    recognizer.SetWords(True)
    return recognizer

def reopen_audio_stream(pa_instance):
    """Reopen the audio stream"""
    global pa
    if pa_instance:
        pa = pa_instance
    else:
        logger.error("PyAudio instance not provided")
        return None

    try:
        reopened_stream = pa.open(
            rate=SAMPLE_RATE,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=FRAME_LENGTH
        )
        logger.info("Audio stream reopened successfully")
        return reopened_stream
    except Exception as e:
        logger.error(f"Failed to reopen audio stream: {e}", exc_info=True)
        return None

def is_wake_word_in_text(text, wake_word):
    """Check if the wake word is in the transcribed text"""
    text = text.lower()
    wake_word = wake_word.lower()
    
    # Direct match
    if wake_word in text.split():
        return True
    
    return False

def listen_for_interrupt_internal():
    """Enhanced interrupt detection that can interrupt both TTS and LLM processing"""
    global interrupt_stream, interrupt_recognizer, interrupt_detection_active, pa, model
    
    if hasattr(listen_for_interrupt_internal, '_running') and listen_for_interrupt_internal._running:
        logger.warning("Interrupt detection thread already running")
        return

    listen_for_interrupt_internal._running = True
    interrupt_detection_active = True
    
    try:
        # Initialize interrupt-specific recognizer and stream
        if not model or not pa:
            logger.error("Voice detection not properly initialized for interrupt detection")
            return
            
        # Create separate recognizer for interrupt detection
        interrupt_recognizer_local = KaldiRecognizer(model, SAMPLE_RATE)
        interrupt_recognizer_local.SetWords(True)
        
        # Create separate audio stream for interrupt detection
        try:
            interrupt_stream_local = pa.open(
                rate=SAMPLE_RATE,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=FRAME_LENGTH
            )
            logger.debug("Interrupt detection audio stream opened")
        except Exception as stream_error:
            logger.error(f"Failed to open interrupt detection stream: {stream_error}")
            return
        
        logger.info("Starting interrupt detection thread")
        print("*** DEBUG: Interrupt detection thread started successfully ***")
        
        while config.playback_in_progress and not config.interrupt_playback and interrupt_detection_active:
            try:
                data = interrupt_stream_local.read(FRAME_LENGTH, exception_on_overflow=False)
                
                if interrupt_recognizer_local.AcceptWaveform(data):
                    result_json = interrupt_recognizer_local.Result()
                    result = json.loads(result_json)
                    text = result.get("text", "").lower().strip()
                    
                    if text:
                        print(f"*** DEBUG: Heard in interrupt thread: '{text}' ***")
                        logger.debug(f"Interrupt thread heard: '{text}'")
                    
                    # Check for interrupt phrase
                    if INTERRUPT_PHRASE.lower() in text:
                        print(f"*** INTERRUPT DETECTED: '{text}' contains '{INTERRUPT_PHRASE}' ***")
                        logger.info(f"*** INTERRUPT PHRASE DETECTED: '{text}' contains '{INTERRUPT_PHRASE}' ***")
                        config.interrupt_playback = True
                        
                        # Add interrupt to conversation history if available
                        try:
                            from voice.llm import add_to_conversation_history
                            add_to_conversation_history("user", f"[INTERRUPTED: {text}]")
                            logger.info("Added interrupt to conversation history")
                        except Exception as hist_error:
                            logger.debug(f"Could not add interrupt to conversation history: {hist_error}")
                        
                        print(f"*** DEBUG: Set interrupt_playback=True ***")
                        break
                        
                # Small sleep to prevent excessive CPU usage
                time.sleep(0.01)

            except IOError as e:
                logger.error(f"IOError reading from interrupt stream: {e}")
                break
            except Exception as e:
                logger.error(f"Error in interrupt detection loop: {e}")
                break

        print(f"*** DEBUG: Exited interrupt loop - playback_in_progress={config.playback_in_progress}, interrupt_playback={config.interrupt_playback} ***")

    except Exception as e:
        print(f"*** DEBUG: Exception in interrupt detection: {e} ***")
        logger.error(f"Error in interrupt detection thread: {e}", exc_info=True)
    finally:
        # Cleanup interrupt detection resources
        try:
            if 'interrupt_stream_local' in locals() and interrupt_stream_local:
                interrupt_stream_local.stop_stream()
                interrupt_stream_local.close()
                logger.debug("Closed interrupt detection stream")
        except Exception as cleanup_error:
            logger.debug(f"Error cleaning up interrupt stream: {cleanup_error}")
        
        interrupt_detection_active = False
        listen_for_interrupt_internal._running = False
        print("*** DEBUG: Interrupt detection thread finished and marked as not running ***")
        logger.debug(f"Interrupt detection thread finished. Final state - interrupt_playback={config.interrupt_playback}")