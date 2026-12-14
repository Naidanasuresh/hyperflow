# Security and Audio Consent

## Cloud Audio Consent

- Audio processing via `/v1/transcriptions` is blocked (`403 CONSENT_REQUIRED`) unless the authenticated user has explicitly enabled `cloud_audio_consent` in `/v1/settings`.
- Both Windows and Android clients present clear disclosure that audio is sent through Hyperflow's backend to Sarvam AI.

## Audio Privacy & Temporary Recording Cleanup

- Raw audio is **never** persisted to Appwrite or backend long-term storage.
- Temporary desktop/backend `rec-*.wav` files are tracked and deleted immediately after completion, failure, timeout, or cancellation, and stale `rec-*.wav` files are cleaned at startup without touching active recordings.
- Release builds (`APP_ENV=production|release|staging` or Rust release profile) force `effective_recording_retention = false`.

## API Hardening

- Server-side Appwrite JWT validation (`GET /account`); user IDs are never trusted from request bodies.
- Per-user RPM rate limiting (`429 RATE_LIMITED`) and ASGI upload-size limiting (`413 PAYLOAD_TOO_LARGE`) before multipart buffering.
- `SARVAM_API_KEY` and `APPWRITE_API_KEY` reside strictly on the backend.
