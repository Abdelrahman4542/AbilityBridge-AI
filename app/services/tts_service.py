"""Generate Arabic or English speech for playback by the browser."""
import asyncio
import re


def synthesize(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 1200:
        raise ValueError("Choose between 1 and 1,200 characters to read.")
    import edge_tts

    voices = {"ar": "ar-EG-SalmaNeural", "en": "en-US-JennyNeural"}
    chunks = []
    language = None
    for token in re.findall(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufeff]+|[A-Za-z]+|[^\w]+|.", text, flags=re.DOTALL):
        current = language
        if any(char.isalpha() for char in token):
            current = "ar" if re.match(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufeff]", token) else "en"
        if not chunks or current != language:
            chunks.append([current or "en", token])
        else:
            chunks[-1][1] += token
        language = current

    async def render():
        audio = bytearray()
        for language, chunk in chunks:
            if not any(char.isalnum() for char in chunk):
                continue
            speech = edge_tts.Communicate(chunk, voices[language], connect_timeout=5, receive_timeout=10)
            async for item in speech.stream():
                if item["type"] == "audio":
                    audio.extend(item["data"])
        if not audio:
            raise ValueError("No readable text was provided.")
        return bytes(audio)

    try:
        return asyncio.run(asyncio.wait_for(render(), timeout=20))
    except ValueError:
        raise
    except Exception as error:
        raise RuntimeError("The online voice is unavailable. Try the device voice.") from error
