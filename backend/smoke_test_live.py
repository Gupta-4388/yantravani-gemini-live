import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(Path(__file__).with_name(".env"))
MODEL = os.getenv("AISTUDIO_LIVE_MODEL", "gemini-2.5-flash-native-audio-preview-12-2025")


async def main() -> None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or "your_google_ai_studio" in api_key:
        raise RuntimeError("Set a real GEMINI_API_KEY in backend/.env first.")

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        output_audio_transcription=types.AudioTranscriptionConfig(),
    )

    audio_bytes, transcripts = 0, []
    async with client.aio.live.connect(model=MODEL, config=config) as session:
        await session.send_client_content(
            turns=types.Content(
                role="user",
                parts=[types.Part.from_text(text="Namaste! VMC-04 pe Alarm 4012 aa raha hai, Hinglish mein 1 line bolo ki tum ready ho.")],
            ),
            turn_complete=True,
        )
        async for msg in session.receive():
            if msg.data:
                audio_bytes += len(msg.data)
            sc = msg.server_content
            if sc and sc.output_transcription and sc.output_transcription.text:
                transcripts.append(sc.output_transcription.text)
            if sc and sc.turn_complete:
                break

    print(f"Model: {MODEL} | Audio bytes: {audio_bytes} | Transcript: {''.join(transcripts).strip()}")
    assert audio_bytes > 0 or transcripts, "No audio or transcript returned from Live API."
    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())
