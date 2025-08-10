#!/usr/bin/env python3
"""
Basic test of Claude voice integration
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'src'))

from claude_wrapper import ClaudeVoiceWrapper

def test_wrapper():
    """Test basic wrapper functionality"""
    print("Testing Claude Voice Wrapper...")
    
    wrapper = ClaudeVoiceWrapper()
    
    # Test without actually starting Claude
    print("✓ Wrapper created")
    
    # Test TTS toggle
    initial = wrapper.tts_enabled
    toggled = wrapper.toggle_tts()
    assert toggled != initial
    print(f"✓ TTS toggle works (was {initial}, now {toggled})")
    
    print("\nAll tests passed!")

if __name__ == "__main__":
    test_wrapper()