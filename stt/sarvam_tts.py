"""
Sarvam AI Text-to-Speech (TTS) Client — Voice Output for RAG answers.
Model: bulbul:v2. Returns base64-encoded WAV audio.
Creates a complete voice-in → voice-out pipeline.
"""

import base64
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

SARVAM_TTS_ENDPOINT = "https://api.sarvam.ai/text-to-speech"


class SarvamTTSClient:
    """Converts text answers to spoken audio via Sarvam bulbul:v2."""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or config.SARVAM_API_KEY or os.getenv("SARVAM_API_KEY", "")

    def synthesize(
        self,
        text: str,
        language_code: str = "hi",
        speaker: str = None,
        model: str = None,
    ) -> Dict[str, Any]:
        """
        Convert text to speech audio.
        Returns dict with 'audio_base64', 'content_type', 'latency_ms'.
        """
        if not self.api_key:
            return {"audio_base64": "", "error": "SARVAM_API_KEY not configured", "latency_ms": 0.0}

        if not text or not text.strip():
            return {"audio_base64": "", "error": "Empty text", "latency_ms": 0.0}

        # Truncate to Sarvam limit (2500 chars for bulbul:v2)
        text = text.strip()[:2400]

        lang_info = config.get_language_info(language_code)
        sarvam_lang = lang_info.get("sarvam_code", "hi-IN")
        tts_model = model or config.SARVAM_TTS_MODEL
        tts_speaker = speaker or config.SARVAM_TTS_SPEAKER

        headers = {
            "api-subscription-key": self.api_key,
            "Content-Type": "application/json",
        }

        payload = {
            "inputs": [text],
            "target_language_code": sarvam_lang,
            "speaker": tts_speaker,
            "model": tts_model,
        }

        t0 = time.perf_counter()
        try:
            resp = requests.post(SARVAM_TTS_ENDPOINT, headers=headers, json=payload, timeout=15)
            elapsed_ms = (time.perf_counter() - t0) * 1000

            if resp.status_code == 200:
                res_json = resp.json()
                audios = res_json.get("audios", [])
                audio_b64 = audios[0] if audios else ""

                return {
                    "audio_base64": audio_b64,
                    "content_type": "audio/wav",
                    "language": sarvam_lang,
                    "speaker": tts_speaker,
                    "model": tts_model,
                    "latency_ms": round(elapsed_ms, 2),
                    "error": None,
                }
            else:
                return {
                    "audio_base64": "",
                    "error": f"HTTP {resp.status_code}: {resp.text[:200]}",
                    "latency_ms": round(elapsed_ms, 2),
                }

        except Exception as e:
            elapsed_ms = (time.perf_counter() - t0) * 1000
            return {
                "audio_base64": "",
                "error": f"{type(e).__name__}: {str(e)}",
                "latency_ms": round(elapsed_ms, 2),
            }


_TTS_CLIENT = None

def get_tts_client() -> SarvamTTSClient:
    global _TTS_CLIENT
    if _TTS_CLIENT is None:
        _TTS_CLIENT = SarvamTTSClient()
    return _TTS_CLIENT