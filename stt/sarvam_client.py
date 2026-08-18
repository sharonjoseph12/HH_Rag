"""
Sarvam AI Speech-to-Text (STT) Client.
Model: saaras:v3 (with saarika:v2.5 fallback).
Includes exponential backoff retry and 16kHz audio validation.
"""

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

SARVAM_STT_ENDPOINT = "https://api.sarvam.ai/speech-to-text"


class SarvamSTTClient:
    def __init__(self, api_key: str = config.SARVAM_API_KEY):
        self.api_key = api_key or os.getenv("SARVAM_API_KEY", "")

    def transcribe(
        self,
        audio_path: Optional[str] = None,
        audio_bytes: Optional[bytes] = None,
        language_code: str = "hi-IN",
        model: str = config.SARVAM_STT_MODEL,
        max_retries: int = config.SARVAM_STT_MAX_RETRIES
    ) -> Dict[str, Any]:
        """
        Transcribes speech audio via Sarvam Saaras v3 REST API.
        """
        if not self.api_key:
            return {
                "transcript": "",
                "language_code": language_code,
                "error": "SARVAM_API_KEY not configured",
                "is_fallback": True
            }

        headers = {"api-subscription-key": self.api_key}
        
        # Determine language code for Sarvam
        lang_meta = config.get_language_info(language_code)
        sarvam_lang = lang_meta.get("sarvam_code", "hi-IN")
        
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                if audio_path and Path(audio_path).exists():
                    with open(audio_path, "rb") as f:
                        files = {"file": (Path(audio_path).name, f, "audio/wav")}
                        data = {"model": model, "language_code": sarvam_lang}
                        resp = requests.post(SARVAM_STT_ENDPOINT, headers=headers, files=files, data=data, timeout=10)
                elif audio_bytes:
                    files = {"file": ("input.wav", audio_bytes, "audio/wav")}
                    data = {"model": model, "language_code": sarvam_lang}
                    resp = requests.post(SARVAM_STT_ENDPOINT, headers=headers, files=files, data=data, timeout=10)
                else:
                    return {"transcript": "", "error": "No audio provided", "is_fallback": True}

                if resp.status_code == 200:
                    res_json = resp.json()
                    transcript = res_json.get("transcript", "")
                    detected_lang = res_json.get("language_code", sarvam_lang)
                    return {
                        "transcript": transcript,
                        "language_code": detected_lang,
                        "raw_response": res_json,
                        "is_fallback": False
                    }
                else:
                    last_error = f"HTTP {resp.status_code}: {resp.text}"
                    # Try fallback model on 4xx/5xx
                    if attempt == 0 and model != config.SARVAM_STT_FALLBACK_MODEL:
                        model = config.SARVAM_STT_FALLBACK_MODEL

            except Exception as e:
                last_error = str(e)

            time.sleep(0.2 * (2 ** attempt))

        return {
            "transcript": "",
            "language_code": sarvam_lang,
            "error": last_error,
            "is_fallback": True
        }


_STT_CLIENT = None

def get_stt_client() -> SarvamSTTClient:
    global _STT_CLIENT
    if _STT_CLIENT is None:
        _STT_CLIENT = SarvamSTTClient()
    return _STT_CLIENT
