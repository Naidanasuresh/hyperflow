# Hyperflow Dwani API Documentation (`v1`)

Base URL (local): `http://127.0.0.1:8787`

All `/v1/*` endpoints (except `/v1/languages`) require `Authorization: Bearer <appwrite_jwt>`.

## Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Service health and `ai_provider: "sarvam_ai_only"` |
| `GET` | `/ready` | Read-only Appwrite connectivity & Sarvam config status |
| `GET` | `/v1/auth/session` | Verified Appwrite user session (`$id`) |
| `GET` | `/v1/languages` | Supported 6 languages (`te-IN`, `hi-IN`, `ta-IN`, `kn-IN`, `ml-IN`, `en-IN`) and scripts (`native`, `roman`) |
| `GET` / `PUT` | `/v1/settings` | User-isolated language, shortcut, and `cloud_audio_consent` settings |
| `GET` | `/v1/usage` | Quota, used, reserved, and remaining audio milliseconds |
| `POST` | `/v1/transcriptions` | Multipart PCM WAV upload (`file`, `source_language`, `target_language`, `output_script`, `job_id`) + `Idempotency-Key` |
| `POST` | `/v1/transcriptions/{job_id}/cancel` | Cancel an active or pending transcription job |
| `POST` | `/v1/translations` | Text translation via Sarvam Mayura v1 |
| `POST` | `/v1/transliterations` | Same-language script conversion via Sarvam Transliterate |

## Standard Error Codes

- `401 UNAUTHENTICATED` / `INVALID_TOKEN`: Missing or invalid Appwrite JWT.
- `402 QUOTA_EXCEEDED`: Monthly audio quota exhausted.
- `403 CONSENT_REQUIRED`: `cloud_audio_consent` is `false`.
- `413 PAYLOAD_TOO_LARGE` / `AUDIO_DURATION_EXCEEDED`: Upload exceeds `MAX_AUDIO_BYTES` or 30s limit.
- `415 UNSUPPORTED_MEDIA_TYPE`: Non-WAV upload.
- `429 RATE_LIMITED`: Per-user RPM limit exceeded.
- `503 SARVAM_*` / `504 SARVAM_TIMEOUT`: Upstream Sarvam provider error.
