import speech_recognition as sr
from gtts import gTTS
import os
import tempfile
import uuid
import time
from utils.helpers import clean_text_for_tts

def transcribe_audio(audio_bytes):
    """
    Transcribes audio bytes into text using SpeechRecognition and Google Web Speech API.
    Uses unique temporary file paths per request to prevent concurrency race conditions.
    """
    if not audio_bytes:
        return ""
    
    # Write to a uniquely named temporary file
    temp_dir = tempfile.gettempdir()
    unique_id = uuid.uuid4().hex
    temp_filepath = os.path.join(temp_dir, f"calmmind_input_{unique_id}.wav")
    
    try:
        with open(temp_filepath, "wb") as f:
            f.write(audio_bytes)
        
        recognizer = sr.Recognizer()
        with sr.AudioFile(temp_filepath) as source:
            audio_data = recognizer.record(source)
            text = recognizer.recognize_google(audio_data)
            return text
    except sr.UnknownValueError:
        return "Speech was unclear, please try speaking again or use text chat."
    except sr.RequestError as e:
        return f"Speech recognition service error: {e}"
    except Exception as e:
        return f"Could not process audio: {str(e)}. Please type your message."
    finally:
        if os.path.exists(temp_filepath):
            try:
                os.remove(temp_filepath)
            except Exception:
                pass

def text_to_speech(text):
    """
    Converts text to speech using gTTS and returns the file path of the generated audio.
    Cleans up old audio files older than 5 minutes.
    """
    if not text or not text.strip():
        return None

    # Create temp directory if it doesn't exist
    temp_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp_audio")
    os.makedirs(temp_dir, exist_ok=True)
    
    # Clean text slightly (remove symbols or markdown formatting that sounds weird in speech)
    clean_text = clean_text_for_tts(text)
    
    # Save the output audio file with unique uuid to avoid collision
    unique_hash = uuid.uuid4().hex[:8]
    filename = f"speech_{unique_hash}.mp3"
    filepath = os.path.join(temp_dir, filename)
    
    # Clean up old files in the directory to prevent cluttering (>5 minutes old)
    try:
        now = time.time()
        for file in os.listdir(temp_dir):
            file_path = os.path.join(temp_dir, file)
            if os.path.isfile(file_path):
                if now - os.path.getmtime(file_path) > 300:
                    try:
                        os.remove(file_path)
                    except Exception:
                        pass
    except Exception:
        pass
        
    try:
        tts = gTTS(text=clean_text[:500], lang='en', slow=False)  # cap at 500 characters for speed
        tts.save(filepath)
        return filepath
    except Exception as e:
        print(f"TTS Error: {e}")
        return None
