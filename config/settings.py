import os

# Wake word configuration
WAKE_WORD = os.environ.get("WAKE_WORD", "claude")
WAKE_WORDS = ["claude", "hey claude", "okay claude"]
WAKE_SOUND_FILE = "assets/sounds/harp_sound.wav"

# Audio settings
SAMPLE_RATE = 16000
FRAME_LENGTH = 4000
SAMPLE_WIDTH = 2
RECORDING_BUFFER_SECONDS = 5
MIN_RECORDING_SECONDS = 0.5
MAX_RECORDING_SECONDS = 30
SPEECH_TIMEOUT_SECONDS = 2.0
ENERGY_THRESHOLD = 270
POST_WAKEWORD_DELAY = 0.4

# TTS Configuration
TTS_URL = os.environ.get("TTS_URL", "http://100.82.120.44:8000/v1/audio/speech")
TTS_VOICE = os.environ.get("TTS_VOICE", "af_bella")
TTS_MODEL = os.environ.get("TTS_MODEL", "tts-1-hd")
TTS_RANDOM_VOICE = os.environ.get("TTS_RANDOM_VOICE", "false").lower() == "true"
TTS_AVAILABLE_VOICES = [
    "af_bella", "af_heart", "af_isabella", "af_nicole", "af_sarah", "af_sky",
    "am_adam", "am_michael", "bm_george"
]

# Whisper settings for STT
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base.en")
WHISPER_NO_SPEECH_THRESHOLD = 0.3
WHISPER_LOG_PROB_THRESHOLD = -1.5

# Claude integration
CLAUDE_COMMAND = os.environ.get("CLAUDE_COMMAND", "claude")
CLAUDE_TIMEOUT = 120

# Interrupt handling
INTERRUPT_PHRASE = "stop"
INTERRUPT_ENABLED = True

# Confirmation audio
CONFIRMATION_ENABLED = True
CONFIRMATION_USE_CACHE = True
CONFIRMATION_CONTEXT_AWARE = True

# Logging
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
LOG_FILE = "claude_voice.log"