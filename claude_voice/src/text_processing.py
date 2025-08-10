"""
Text processing utilities for TTS
"""
import re
import logging

logger = logging.getLogger(__name__)

def normalize_text_for_tts(text):
    """
    Normalize text for TTS output
    - Remove markdown formatting
    - Clean up special characters
    - Expand abbreviations
    """
    if not text:
        return ""
    
    # Remove markdown code blocks
    text = re.sub(r'```[\s\S]*?```', '', text)
    
    # Remove inline code
    text = re.sub(r'`[^`]+`', '', text)
    
    # Remove markdown links
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    
    # Remove markdown bold/italic
    text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^\*]+)\*', r'\1', text)
    text = re.sub(r'__([^_]+)__', r'\1', text)
    text = re.sub(r'_([^_]+)_', r'\1', text)
    
    # Remove headers
    text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
    
    # Clean up multiple spaces
    text = re.sub(r'\s+', ' ', text)
    
    # Expand common abbreviations
    abbreviations = {
        'Dr.': 'Doctor',
        'Mr.': 'Mister',
        'Mrs.': 'Missus',
        'Ms.': 'Miss',
        'vs.': 'versus',
        'etc.': 'et cetera',
        'i.e.': 'that is',
        'e.g.': 'for example',
    }
    
    for abbr, expansion in abbreviations.items():
        text = text.replace(abbr, expansion)
    
    return text.strip()

def process_thinking_tags(text):
    """
    Process or remove thinking tags from text
    """
    # Remove content between <thinking> tags
    text = re.sub(r'<thinking>.*?</thinking>', '', text, flags=re.DOTALL)
    
    # Remove any XML-style tags
    text = re.sub(r'<[^>]+>', '', text)
    
    return text.strip()

def split_into_sentences(text):
    """
    Split text into sentences for better TTS processing
    """
    # Simple sentence splitter
    sentences = re.split(r'[.!?]+', text)
    
    # Filter out empty sentences and clean up
    sentences = [s.strip() for s in sentences if s.strip()]
    
    return sentences

def is_code_block(text):
    """
    Check if text appears to be a code block
    """
    code_indicators = [
        '```',
        'def ',
        'class ',
        'import ',
        'function ',
        'const ',
        'var ',
        'let ',
        '{',
        '}',
        ';',
        '//',
        '/*',
        '#include',
    ]
    
    return any(indicator in text for indicator in code_indicators)