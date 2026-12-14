# Sarvam AI Integration

**Strict AI Provider Policy:** Sarvam AI is the only permitted AI provider in Hyperflow Dwani. No OpenAI, Gemini, Claude, Whisper, Qwen, OPUS-MT, IndicTrans2, or local ASR/NMT models are used.

## Integrated Services (`apps/api/app/sarvam_client.py`)

| Service | Endpoint | Model | Purpose |
|---|---|---|---|
| Speech-to-Text | `POST https://api.sarvam.ai/speech-to-text` | `saaras:v4` | Speech recognition (up to 30s PCM WAV) |
| Translation | `POST https://api.sarvam.ai/translate` | `mayura:v1` | Cross-language translation (native & `roman` script) |
| Transliteration | `POST https://api.sarvam.ai/transliterate` | — | Same-language script conversion (e.g., Telugu → Tenglish) |

## Shortest Valid Pipeline Routing

1. **Same language + `native` (or `en-IN`):** `["asr"]` (1 Sarvam call).
2. **Same language + `roman` (non-`en-IN`):** `["asr", "transliterate"]` (2 Sarvam calls).
3. **Different language + `native` or `roman`:** `["asr", "translate"]` using `mayura:v1` with `output_script="fully-native"` or `"roman"` (2 Sarvam calls).

If a downstream `translate` or `transliterate` call fails after ASR succeeds, the API preserves and returns `raw_transcript` alongside the structured error code (`SARVAM_UNAVAILABLE`, `SARVAM_TIMEOUT`, etc.).

## Controls & Telemetry

- `SARVAM_API_KEY` is server-side only and never logged or exposed to clients.
- `SARVAM_LIVE_ENABLED` defaults to `false` to prevent accidental credit consumption.
- Transient failures (`429`, `5xx`, timeouts, network errors) use bounded retries (max 3 attempts); `400/401/402/403/413` never retry.
- Captures `sarvam_api_latency_ms` and `x-credits-balance` response headers.
