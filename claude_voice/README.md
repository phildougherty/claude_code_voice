# Claude Voice Assistant

Voice-enabled wrapper for Claude Code that allows hands-free interaction.

## Features

- 🎤 Wake word detection ("Claude", "Hey Claude")
- 🗣️ Text-to-speech for Claude's responses
- 🎧 Speech-to-text for voice commands
- 🔊 Multiple TTS voices available
- ⚡ Real-time streaming responses
- 🛑 Interrupt capability

## Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Make sure your TTS server is running
# Default: http://100.82.120.44:8000/v1/audio/speech
```

## Usage

### Basic Usage

```bash
# Run in text mode (for testing)
python main.py

# Run with TTS disabled
python main.py --no-tts

# Run with debug logging
python main.py --debug
```

### Configure Claude Code Hooks

To enable voice output from Claude Code, add the hooks configuration:

```bash
# Copy hook settings to Claude Code config directory
# Location varies by system, typically:
# ~/.config/claude-code/settings.json
```

### Environment Variables

```bash
# TTS Configuration
export TTS_URL="http://100.82.120.44:8000/v1/audio/speech"
export TTS_VOICE="af_bella"

# Wake word
export WAKE_WORD="claude"

# Claude command (if not in PATH)
export CLAUDE_COMMAND="/path/to/claude"
```

## Architecture

```
main.py                 # Entry point
├── claude_wrapper.py   # Subprocess management
├── tts.py             # Text-to-speech
├── wake_detection.py  # Wake word detection
└── hooks/             # Claude Code integration
    └── voice_hook.py  # Output capture hook
```

## TODO

- [ ] Full voice mode with wake word detection
- [ ] Whisper integration for STT
- [ ] Voice activity detection
- [ ] Multi-CLI support (gemini-cli, cursor-cli)
- [ ] Voice customization UI
- [ ] Background listening mode