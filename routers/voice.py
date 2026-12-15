import os
from fastapi import APIRouter, UploadFile, File, HTTPException, Request, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import services.voice_service as voice_service
from utils.auth import get_current_user_id
from utils.limiter import limiter, get_user_or_ip_key

router = APIRouter()

MAX_AUDIO_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


class TTSSchema(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000, description="Text to convert to speech")


@router.post("/transcribe")
@limiter.limit("10/minute", key_func=get_user_or_ip_key)
async def transcribe_audio_endpoint(
    request: Request,
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user_id),
):
    """
    Transcribes uploaded audio files for authenticated users.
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
@limiter.limit("20/minute", key_func=get_user_or_ip_key)
def text_to_speech_endpoint(
    request: Request,
    data: TTSSchema,
    user_id: int = Depends(get_current_user_id),
):
    """
    Converts text to an MP3 speech audio file for authenticated users.
    """
    clean_text = data.text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Text cannot be empty.")

    filepath = voice_service.text_to_speech(clean_text)
    if not filepath or not os.path.exists(filepath):
        raise HTTPException(status_code=502, detail="Failed to synthesize speech audio.")

    return FileResponse(filepath, media_type="audio/mpeg", filename=os.path.basename(filepath))
