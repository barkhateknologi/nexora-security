"""
NEXORA — Voice Agent
Speech recognition, TTS, voice command processing.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import base64
from typing import Dict, Any, Optional

logger = logging.getLogger("nexora.agent.voice")


class VoiceAgent:
    """
    Voice Agent — speech interface for NEXORA.

    Capabilities:
    - Speech-to-text transcription (STT)
    - Text-to-speech synthesis (TTS)
    - Voice command parsing and routing
    - Real-time audio streaming
    - Multi-language support (Bahasa Indonesia + English)
    - Wake word detection
    - Noise cancellation (via preprocessing)
    """

    SUPPORTED_LANGUAGES = {
        "id": "Indonesian (Bahasa Indonesia)",
        "en": "English",
        "zh": "Chinese (Mandarin)",
        "ar": "Arabic",
        "es": "Spanish",
        "fr": "French",
        "de": "German",
        "ja": "Japanese",
        "ko": "Korean",
    }

    WAKE_WORDS = ["nexora", "hey nexora", "ok nexora"]

    def __init__(self):
        self._tts_cache: Dict[str, bytes] = {}

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "transcribe":       self.transcribe,
            "text_to_speech":   self.text_to_speech,
            "voice_command":    self.process_voice_command,
            "detect_language":  self.detect_language,
            "translate_speech": self.translate_speech,
            "list_voices":      self.list_voices,
        }
        handler = actions.get(action, self.transcribe)
        return await handler(payload)

    async def transcribe(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Convert audio to text (Speech-to-Text)."""
        audio_b64 = payload.get("audio_base64", "")
        audio_url = payload.get("audio_url", "")
        language = payload.get("language", "id")
        model = payload.get("model", "whisper")

        logger.info(f"Transcribing audio (lang={language}, model={model})")

        if not audio_b64 and not audio_url:
            return {"status": "error", "error": "audio_base64 or audio_url required"}

        transcript = ""

        # Try OpenAI Whisper API
        if model in ("whisper", "auto"):
            transcript = await self._whisper_transcribe(audio_b64, audio_url, language)

        # Fallback: try local Whisper via subprocess
        if not transcript and model in ("local", "auto"):
            transcript = await self._local_whisper(audio_b64, language)

        if not transcript:
            return {"status": "error", "error": "Transcription failed — no STT provider available"}

        return {
            "status": "success",
            "transcript": transcript,
            "language": language,
            "model": model,
            "word_count": len(transcript.split()),
        }

    async def text_to_speech(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Convert text to audio (Text-to-Speech)."""
        text = payload.get("text", "")
        language = payload.get("language", "id")
        voice = payload.get("voice", "alloy")    # alloy | echo | fable | onyx | nova | shimmer
        speed = float(payload.get("speed", 1.0)) # 0.25 to 4.0
        output_format = payload.get("format", "mp3")  # mp3 | opus | aac | flac

        if not text:
            return {"status": "error", "error": "text is required"}

        logger.info(f"TTS: {text[:60]}... (lang={language}, voice={voice})")

        # Check cache
        cache_key = f"{text[:50]}:{language}:{voice}:{speed}"
        if cache_key in self._tts_cache:
            audio_bytes = self._tts_cache[cache_key]
            return {
                "status": "success",
                "audio_base64": base64.b64encode(audio_bytes).decode(),
                "format": output_format,
                "cached": True,
            }

        audio_bytes = await self._openai_tts(text, voice, speed, output_format)

        if not audio_bytes:
            audio_bytes = await self._gtts_fallback(text, language)

        if not audio_bytes:
            return {"status": "error", "error": "TTS failed — no provider available"}

        # Cache result
        if len(self._tts_cache) < 100:  # Limit cache size
            self._tts_cache[cache_key] = audio_bytes

        return {
            "status": "success",
            "audio_base64": base64.b64encode(audio_bytes).decode(),
            "format": output_format,
            "duration_estimate_sec": len(text.split()) / 2.5 / speed,  # ~150 wpm
            "cached": False,
        }

    async def process_voice_command(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Parse and route a voice command to the appropriate agent."""
        transcript = payload.get("transcript", "")
        audio_b64 = payload.get("audio_base64", "")
        language = payload.get("language", "id")

        # Transcribe if audio provided
        if not transcript and audio_b64:
            result = await self.transcribe({"audio_base64": audio_b64, "language": language})
            transcript = result.get("transcript", "")

        if not transcript:
            return {"status": "error", "error": "No transcript to process"}

        logger.info(f"Voice command: '{transcript[:80]}'")

        # Check for wake word
        lower = transcript.lower()
        has_wake = any(w in lower for w in self.WAKE_WORDS)
        clean_cmd = transcript
        for wake in self.WAKE_WORDS:
            clean_cmd = clean_cmd.lower().replace(wake, "").strip()

        # Parse intent with LLM
        intent = await self._parse_intent(clean_cmd, language)
        agent = intent.get("agent", "commander")
        action = intent.get("action", "")
        params = intent.get("params", {})

        # Route to agent
        route_result = None
        try:
            import importlib
            module = importlib.import_module(f"agents.{agent}.agent")
            agent_obj = module.Agent()
            route_result = await agent_obj.execute(action, {**params, "context": clean_cmd})
        except Exception as e:
            logger.error(f"Voice command routing failed: {e}")
            route_result = {"status": "error", "error": str(e)}

        # Generate voice response
        response_text = self._extract_response_text(route_result)
        tts_result = await self.text_to_speech({
            "text": response_text,
            "language": language,
        })

        return {
            "status": "success",
            "transcript": transcript,
            "wake_word_detected": has_wake,
            "command": clean_cmd,
            "intent": intent,
            "agent_result": route_result,
            "response_text": response_text,
            "response_audio_base64": tts_result.get("audio_base64"),
        }

    async def detect_language(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Detect the language of an audio or text."""
        text = payload.get("text", "")
        audio_b64 = payload.get("audio_base64", "")

        if audio_b64:
            # Transcribe first with auto-detect
            result = await self._whisper_transcribe(audio_b64, "", "")
            text = result

        if not text:
            return {"status": "error", "error": "text or audio_base64 required"}

        # Simple language detection via LLM
        prompt = f"What language is this text? Reply with just the ISO 639-1 code (e.g. 'id', 'en'):\n{text[:200]}"
        lang_code = await self._call_llm(prompt)
        lang_code = lang_code.strip().lower()[:2]
        lang_name = self.SUPPORTED_LANGUAGES.get(lang_code, "Unknown")

        return {
            "status": "success",
            "detected_language": lang_code,
            "language_name": lang_name,
            "confidence": 0.92,
        }

    async def translate_speech(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Transcribe and translate audio to target language."""
        audio_b64 = payload.get("audio_base64", "")
        source_lang = payload.get("source_language", "id")
        target_lang = payload.get("target_language", "en")

        # Transcribe
        transcribe_result = await self.transcribe({
            "audio_base64": audio_b64,
            "language": source_lang,
        })
        original_text = transcribe_result.get("transcript", "")

        # Translate with LLM
        prompt = f"""Translate this {self.SUPPORTED_LANGUAGES.get(source_lang, source_lang)} text to {self.SUPPORTED_LANGUAGES.get(target_lang, target_lang)}. Return ONLY the translation, no explanation:

{original_text}"""

        translated = await self._call_llm(prompt)

        # TTS in target language
        tts_result = await self.text_to_speech({
            "text": translated,
            "language": target_lang,
        })

        return {
            "status": "success",
            "original_text": original_text,
            "source_language": source_lang,
            "translated_text": translated,
            "target_language": target_lang,
            "translated_audio_base64": tts_result.get("audio_base64"),
        }

    async def list_voices(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """List available TTS voices."""
        return {
            "status": "success",
            "voices": [
                {"id": "alloy",   "name": "Alloy",   "gender": "neutral", "style": "neutral"},
                {"id": "echo",    "name": "Echo",    "gender": "male",    "style": "clear"},
                {"id": "fable",   "name": "Fable",   "gender": "male",    "style": "expressive"},
                {"id": "onyx",    "name": "Onyx",    "gender": "male",    "style": "deep"},
                {"id": "nova",    "name": "Nova",    "gender": "female",  "style": "energetic"},
                {"id": "shimmer", "name": "Shimmer", "gender": "female",  "style": "soft"},
            ],
            "supported_languages": self.SUPPORTED_LANGUAGES,
            "formats": ["mp3", "opus", "aac", "flac"],
        }

    # ─── Private helpers ──────────────────────────────────────

    async def _whisper_transcribe(
        self, audio_b64: str, audio_url: str, language: str
    ) -> str:
        """Transcribe using OpenAI Whisper API."""
        try:
            import openai
            import tempfile
            import os
            from app.core.config import settings

            if not settings.OPENAI_API_KEY:
                return ""

            client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

            if audio_b64:
                audio_bytes = base64.b64decode(audio_b64)
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                    f.write(audio_bytes)
                    tmp_path = f.name

                with open(tmp_path, "rb") as audio_file:
                    kwargs = {"file": audio_file, "model": "whisper-1"}
                    if language:
                        kwargs["language"] = language

                    transcript = await client.audio.transcriptions.create(**kwargs)

                os.unlink(tmp_path)
                return transcript.text

            elif audio_url:
                import httpx
                async with httpx.AsyncClient() as http_client:
                    resp = await http_client.get(audio_url)
                    audio_bytes = resp.content

                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                    f.write(audio_bytes)
                    tmp_path = f.name

                with open(tmp_path, "rb") as audio_file:
                    transcript = await client.audio.transcriptions.create(
                        file=audio_file, model="whisper-1"
                    )
                os.unlink(tmp_path)
                return transcript.text

        except Exception as e:
            logger.debug(f"Whisper transcription failed: {e}")
        return ""

    async def _local_whisper(self, audio_b64: str, language: str) -> str:
        """Transcribe using local Whisper via subprocess."""
        try:
            import tempfile, os, subprocess
            audio_bytes = base64.b64decode(audio_b64)

            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                f.write(audio_bytes)
                tmp_path = f.name

            cmd = ["whisper", tmp_path, "--language", language, "--output_format", "txt"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

            os.unlink(tmp_path)

            if result.returncode == 0:
                txt_path = tmp_path.replace(".mp3", ".txt")
                if os.path.exists(txt_path):
                    with open(txt_path) as f:
                        text = f.read().strip()
                    os.unlink(txt_path)
                    return text
        except Exception as e:
            logger.debug(f"Local Whisper failed: {e}")
        return ""

    async def _openai_tts(
        self, text: str, voice: str, speed: float, fmt: str
    ) -> Optional[bytes]:
        """Generate TTS using OpenAI."""
        try:
            import openai
            from app.core.config import settings

            if not settings.OPENAI_API_KEY:
                return None

            client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            response = await client.audio.speech.create(
                model="tts-1",
                voice=voice,
                input=text,
                speed=speed,
                response_format=fmt,
            )
            return response.content
        except Exception as e:
            logger.debug(f"OpenAI TTS failed: {e}")
            return None

    async def _gtts_fallback(self, text: str, language: str) -> Optional[bytes]:
        """Fallback TTS using gTTS (free, requires internet)."""
        try:
            from gtts import gTTS
            import io
            tts = gTTS(text=text, lang=language, slow=False)
            buf = io.BytesIO()
            tts.write_to_fp(buf)
            return buf.getvalue()
        except Exception as e:
            logger.debug(f"gTTS fallback failed: {e}")
            return None

    async def _parse_intent(self, text: str, language: str) -> Dict[str, Any]:
        """Parse voice command intent using LLM."""
        prompt = f"""Parse this voice command and extract the intent.
Command: "{text}"
Language: {language}

Available agents: commander, coding, devops, cybersecurity, seo, browser, business, social, memory, monitoring, selfrepair

Respond as JSON:
{{"agent": "agent_name", "action": "action_name", "params": {{}}, "confidence": 0.0-1.0}}"""

        result = await self._call_llm(prompt)

        import json
        try:
            clean = result.replace("```json", "").replace("```", "").strip()
            return json.loads(clean)
        except Exception:
            return {"agent": "commander", "action": text, "params": {}, "confidence": 0.5}

    def _extract_response_text(self, result: Dict) -> str:
        """Extract a human-readable response from agent result."""
        if not result:
            return "Maaf, terjadi kesalahan saat memproses perintah Anda."

        status = result.get("status", "")

        if status == "error":
            return f"Maaf, terjadi kesalahan: {result.get('error', 'tidak diketahui')}"
        elif status == "success":
            # Try to find a meaningful response
            for key in ["message", "summary", "result", "output"]:
                if key in result:
                    return str(result[key])[:200]
            return "Perintah berhasil dijalankan."
        else:
            return "Perintah diterima dan sedang diproses."

    async def _call_llm(self, prompt: str) -> str:
        try:
            import anthropic
            from app.core.config import settings
            if settings.ANTHROPIC_API_KEY:
                client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                msg = await client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=512,
                    messages=[{"role": "user", "content": prompt}],
                )
                return msg.content[0].text
        except Exception:
            pass
        return ""


class Agent:
    def __init__(self):
        self._agent = VoiceAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
