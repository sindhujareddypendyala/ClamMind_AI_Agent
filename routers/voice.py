from fastapi import APIRouter, UploadFile, File, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import os
import services.voice_service as voice_service
from utils.limiter import limiter

router = APIRouter()

MAX_AUDIO_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

class TTSSchema(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000, description="Text to convert to speech")

@router.post("/transcribe")
@limiter.limit("10/minute")
async def transcribe_audio_endpoint(request: Request, file: UploadFile = File(...)):
    """
    Transcribes uploaded audio files.
    Validates file presence, size limits, and delegates to voice service.
    """
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="No audio file was uploaded.")

    content = await file.read()
    if not content or len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty audio file submitted.")

    if len(content) > MAX_AUDIO_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="Audio file exceeds the 10MB size limit.")

    try:
        transcription = voice_service.transcribe_audio(content)
        return {"status": "success", "transcript": transcription}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to transcribe audio: {str(e)}")

@router.post("/tts")
def text_to_speech_endpoint(data: TTSSchema):
    """
    Converts text to an MP3 speech audio file.
    """
    clean_text = data.text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Text cannot be empty.")
    
    filepath = voice_service.text_to_speech(clean_text)
    if not filepath or not os.path.exists(filepath):
        raise HTTPException(status_code=502, detail="Failed to synthesize speech audio.")
        
    return FileResponse(filepath, media_type="audio/mpeg", filename=os.path.basename(filepath))
