import os
import time
import wave
import tempfile
import logging
import pyaudio
from config import (
    SAMPLE_RATE, FRAME_LENGTH, ENERGY_THRESHOLD, 
    SPEECH_TIMEOUT_SECONDS, MAX_RECORDING_SECONDS,
    POST_WAKEWORD_DELAY, WAKE_WORD_EXCLUSION_TIME,
    INITIAL_DETECTION_TIMEOUT, WHISPER_NO_SPEECH_THRESHOLD,
    WHISPER_LOG_PROB_THRESHOLD
)
from utils.audio_helpers import calculate_rms

logger = logging.getLogger(__name__)

# Initialize global variables
pa = None
audio_stream = None
whisper_model = None

def initialize_whisper():
    """Initialize the Whisper model"""
    global whisper_model
    
    if whisper_model is None:
        # Initialize Whisper model
        logger.info("Loading Whisper model...")
        try:
            from faster_whisper import WhisperModel
            whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
            logger.info("Whisper model loaded successfully!")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise
    
    return whisper_model

def record_audio_vad():
    """Record audio using Voice Activity Detection to automatically stop when speech ends"""
    logger.info("Recording audio with voice activity detection...")
    
    from voice.voice_detection import pa, audio_stream
    
    frames = []
    silent_frames = 0
    start_time = time.time()
    max_recording_time = start_time + MAX_RECORDING_SECONDS
    
    # Calculate silence threshold in frames - reduce this for faster response
    silence_threshold_frames = int(SPEECH_TIMEOUT_SECONDS * (SAMPLE_RATE / FRAME_LENGTH))
    
    try:
        # Reduced delay after wake word
        time.sleep(0.2)  # Reduced from POST_WAKEWORD_DELAY
        
        # Reduce wake word exclusion time
        flush_frames = int(0.3 * SAMPLE_RATE / FRAME_LENGTH)  # Reduced from WAKE_WORD_EXCLUSION_TIME
        logger.debug(f"Flushing {flush_frames} frames to exclude wake word")
        for _ in range(flush_frames):
            audio_stream.read(FRAME_LENGTH, exception_on_overflow=False)
        
        # Initial recording phase with reduced timeout
        logger.debug("Starting initial recording phase...")
        speech_detected = False
        initial_frames = []
        initial_start_time = time.time()
        
        # Reduce initial detection timeout for faster response
        initial_detection_timeout = 4.0  # Reduced from INITIAL_DETECTION_TIMEOUT
        
        # Wait for speech to start or timeout
        while not speech_detected and (time.time() - initial_start_time) < initial_detection_timeout:
            pcm = audio_stream.read(FRAME_LENGTH, exception_on_overflow=False)
            initial_frames.append(pcm)
            
            # Check if speech has started with more sensitive threshold
            rms = calculate_rms(pcm)
            energy_threshold = ENERGY_THRESHOLD * 0.8  # More sensitive threshold
            logger.debug(f"Current RMS: {rms}, threshold: {energy_threshold}")
            if rms > energy_threshold:
                speech_detected = True
                logger.debug(f"Speech detected with energy: {rms}")
                # Add all initial frames to the main frames list
                frames.extend(initial_frames)
                break
        
        if not speech_detected:
            logger.info("No speech detected within timeout period")
            return None
        
        # Main recording loop - continue until silence threshold or max time
        # Use a shorter silence period for faster response
        shortened_silence_frames = int(silence_threshold_frames * 0.7)
        logger.debug("Starting main recording phase...")
        while silent_frames < shortened_silence_frames and time.time() < max_recording_time:
            pcm = audio_stream.read(FRAME_LENGTH, exception_on_overflow=False)
            frames.append(pcm)
            
            # Check if speech has ended with slightly more sensitive threshold
            rms = calculate_rms(pcm)
            if rms < energy_threshold:
                silent_frames += 1
            else:
                silent_frames = 0
                
            # Log progress periodically
            if len(frames) % 10 == 0:
                logger.debug(f"Recording in progress: {len(frames)} frames, silent_frames: {silent_frames}/{shortened_silence_frames}, RMS: {rms}")
        
        recording_duration = time.time() - start_time
        logger.info(f"Recording finished after {recording_duration:.2f} seconds")
        
        # Make sure we have enough frames to create a meaningful recording
        # Reduce minimum frames requirement
        min_frames = 3  # Reduced from 5
        if len(frames) < min_frames:
            logger.warning("Recording too short, likely no actual speech")
            return None
        
        # Save to temporary WAV file
        temp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        temp_path = temp_file.name
        logger.debug(f"Saving recording to temporary file: {temp_path}")
        
        with wave.open(temp_path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(pa.get_sample_size(pyaudio.paInt16))
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(b''.join(frames))
        
        logger.info(f"Audio saved to {temp_path}")
        return temp_path
    
    except Exception as e:
        logger.error(f"Error recording audio: {e}")
        raise
    
def transcribe_audio(audio_file):
    """Transcribe audio file using Whisper with enhanced sensitivity"""
    logger.info(f"Transcribing audio file: {audio_file}")
    
    # Ensure whisper model is initialized
    whisper_model = initialize_whisper()
    
    try:
        # Use more sensitive parameters for whisper
        segments, info = whisper_model.transcribe(
            audio_file,
            beam_size=5,
            no_speech_threshold=WHISPER_NO_SPEECH_THRESHOLD,
            log_prob_threshold=WHISPER_LOG_PROB_THRESHOLD,
            condition_on_previous_text=False  # Don't condition on previous text for better accuracy
        )
        
        segments_list = list(segments)  # Convert generator to list
        if not segments_list:
            # Try once more with even looser restrictions
            logger.debug("No segments detected, trying with even looser restrictions")
            segments, info = whisper_model.transcribe(
                audio_file,
                beam_size=5,
                no_speech_threshold=0.1,  # Very low threshold
                log_prob_threshold=-2.0,  # Very low threshold
            )
            segments_list = list(segments)
        
        if not segments_list:
            logger.warning("Transcription produced no segments even with loose restrictions")
            return ""
        
        text = " ".join([segment.text for segment in segments_list])
        logger.info(f"Transcription completed: '{text}'")
        return text.strip()
    
    except Exception as e:
        logger.error(f"Error transcribing audio: {e}")
        return ""
