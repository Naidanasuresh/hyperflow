# Appwrite Configuration Report (Redacted)

## Verified Reference Infrastructure

- **Endpoint:** `https://sgp.cloud.appwrite.io/v1`
- **Project ID:** `dwani`
- **TablesDB Database ID:** `dwani-main`
- **Server API Key:** Stored in server-side `.env` only (`APPWRITE_API_KEY`, redacted; never committed or exposed to clients).

## Authentication Flow

1. Desktop and Android clients authenticate users via Appwrite Auth sessions and obtain a short-lived user JWT (`Account.createJWT()`).
2. Clients send `Authorization: Bearer <jwt>` to the Hyperflow FastAPI backend.
3. The backend verifies the JWT server-side via `GET {APPWRITE_ENDPOINT}/account` with `X-Appwrite-Project` and `X-Appwrite-JWT`.
4. Verified `$id` from Appwrite is the sole authoritative user identity for data isolation.

## Phase 1 Safety Policy

- Production Appwrite data is **not mutated** in Phase 1.
- Existing Dwani tables (`user_profiles`, `cloud_audio_consent_events`, `api_rate_limits`, `usage_events`) are **not written to** by Hyperflow.
- Connectivity checks use read-only `GET /tablesdb/{database_id}`.
