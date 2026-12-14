# Hyperflow — Dwani

**LOW COST. NO COST.**

Cloud-powered multilingual voice productivity SaaS for Indian languages, powered exclusively by **Sarvam AI** (`saaras:v4`, `mayura:v1`, and Sarvam Transliterate) and **Appwrite**.

## Monorepo Structure

- `apps/api`: FastAPI + Python 3.11 cloud backend (JWT auth, Sarvam-only adapter, usage reservation, WAV/PCM validation).
- `apps/windows`: Tauri 2 + React 19 Windows desktop client.
- `apps/android`: Kotlin + Jetpack Compose Android client.
- `packages/shared-contracts`: Canonical 6-language registry, output scripts, processing statuses, and API route constants.
- `docs/`: Architecture, Appwrite configuration, and schema proposals.

## Supported Languages (Strict Launch Scope)

- Telugu (`te-IN`) / Tenglish
- Hindi (`hi-IN`) / Hinglish
- Tamil (`ta-IN`) / Tanglish
- Kannada (`kn-IN`) / Kanglish
- Malayalam (`ml-IN`) / Malayamish
- English (`en-IN`)
