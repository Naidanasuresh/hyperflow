# Appwrite Schema Proposal (`hf_*` Namespaced Tables)

> **Status:** Proposed for review. **No tables have been created or modified in Appwrite.**
> Existing Dwani tables (`user_profiles`, `cloud_audio_consent_events`, `api_rate_limits`, `usage_events`) remain completely untouched.

## Proposed Additive Tables in `dwani-main`

All Hyperflow tables are prefixed with `hf_` and scoped by verified `user_id` (`$id` from Appwrite Auth). Raw audio is **never** stored.

### 1. `hf_user_settings`
- **Row ID:** `user_id` (unique per user)
- **Columns:**
  - `user_id` (string, required)
  - `default_source_language` (string, enum: `te-IN|hi-IN|ta-IN|kn-IN|ml-IN|en-IN`)
  - `default_target_language` (string, enum: `te-IN|hi-IN|ta-IN|kn-IN|ml-IN|en-IN`)
  - `default_output_script` (string, enum: `native|roman`)
  - `push_to_talk_shortcut` (string)
  - `cloud_audio_consent` (boolean, default `false`)
  - `cloud_audio_consent_at` (datetime, nullable)
  - `updated_at` (datetime, required)

### 2. `hf_user_dictionary`
- **Row ID:** UUID
- **Columns:**
  - `user_id` (string, required, indexed)
  - `term` (string, required)
  - `preferred_spelling` (string, required)
  - `language_code` (string, required)
  - `created_at` (datetime, required)

### 3. `hf_history_items`
- **Row ID:** UUID
- **Columns:**
  - `user_id` (string, required, indexed)
  - `source_language` (string, required)
  - `target_language` (string, required)
  - `output_script` (string, required)
  - `operation_type` (string, required)
  - `raw_transcript` (string, nullable)
  - `processed_text` (string, nullable)
  - `status` (string, required)
  - `duration_ms` (integer, required)
  - `created_at` (datetime, required)

### 4. `hf_subscriptions`
- **Row ID:** `user_id`
- **Columns:**
  - `user_id` (string, required)
  - `plan_id` (string, required: `free|pro|power`)
  - `monthly_quota_ms` (integer, required)
  - `status` (string, required: `active|past_due|cancelled`)
  - `period_start` (datetime, required)
  - `period_end` (datetime, required)

### 5. `hf_usage_reservations`
- **Row ID:** `reservation_id` (UUID or idempotency key hash)
- **Columns:**
  - `user_id` (string, required, indexed)
  - `idempotency_key` (string, nullable)
  - `reserved_ms` (integer, required)
  - `actual_ms` (integer, nullable)
  - `status` (string, required: `reserved|committed|released`)
  - `created_at` (datetime, required)
  - `updated_at` (datetime, required)
