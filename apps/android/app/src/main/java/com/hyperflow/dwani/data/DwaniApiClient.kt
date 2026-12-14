package com.hyperflow.dwani.data

import okhttp3.Call
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.File
import java.util.concurrent.TimeUnit

class DwaniApiClient(
    private val baseUrl: String,
    private val authProvider: AuthSessionProvider,
    private val httpClient: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()
) {
    private val cleanBase = baseUrl.trimEnd('/')
    private val jsonMedia = "application/json; charset=utf-8".toMediaType()
    @Volatile
    private var activeCall: Call? = null

    fun cancelActiveRequest() {
        activeCall?.cancel()
        activeCall = null
    }

    fun getSettings(): UserSettings {
        val req = authorizedBuilder(ApiRoutes.SETTINGS).get().build()
        val json = executeJson(req)
        return UserSettings(
            defaultSourceLanguage = parseLanguage(json.optString("default_source_language", "te-IN")),
            defaultTargetLanguage = parseLanguage(json.optString("default_target_language", "te-IN")),
            defaultOutputScript = if (json.optString("default_output_script") == "roman") OutputScript.ROMAN else OutputScript.NATIVE,
            cloudAudioConsent = json.optBoolean("cloud_audio_consent", false)
        )
    }

    fun updateSettings(settings: UserSettings): UserSettings {
        val payload = JSONObject().apply {
            put("default_source_language", settings.defaultSourceLanguage.code)
            put("default_target_language", settings.defaultTargetLanguage.code)
            put("default_output_script", settings.defaultOutputScript.value)
            put("cloud_audio_consent", settings.cloudAudioConsent)
        }
        val req = authorizedBuilder(ApiRoutes.SETTINGS)
            .put(payload.toString().toRequestBody(jsonMedia))
            .build()
        val json = executeJson(req)
        return UserSettings(
            defaultSourceLanguage = parseLanguage(json.optString("default_source_language", settings.defaultSourceLanguage.code)),
            defaultTargetLanguage = parseLanguage(json.optString("default_target_language", settings.defaultTargetLanguage.code)),
            defaultOutputScript = if (json.optString("default_output_script") == "roman") OutputScript.ROMAN else OutputScript.NATIVE,
            cloudAudioConsent = json.optBoolean("cloud_audio_consent", settings.cloudAudioConsent)
        )
    }

    fun getUsage(): UsageSummary {
        val req = authorizedBuilder(ApiRoutes.USAGE).get().build()
        val json = executeJson(req)
        return UsageSummary(
            userId = json.getString("user_id"),
            liveBillingEnabled = json.optBoolean("live_billing_enabled", false),
            planId = json.optString("plan_id", "free"),
            monthlyQuotaMs = json.optLong("monthly_quota_ms", 0L),
            usedMs = json.optLong("used_ms", 0L),
            reservedMs = json.optLong("reserved_ms", 0L),
            remainingMs = json.optLong("remaining_ms", 0L)
        )
    }

    fun translate(
        text: String,
        sourceLanguage: LanguageCode,
        targetLanguage: LanguageCode,
        outputScript: OutputScript = OutputScript.NATIVE,
        mode: TranslationMode = TranslationMode.MODERN_COLLOQUIAL
    ): TranslationResult {
        val payload = JSONObject().apply {
            put("text", text)
            put("source_language", sourceLanguage.code)
            put("target_language", targetLanguage.code)
            put("output_script", outputScript.value)
            put("mode", mode.value)
        }
        val req = authorizedBuilder(ApiRoutes.TRANSLATIONS)
            .post(payload.toString().toRequestBody(jsonMedia))
            .build()
        val json = executeJson(req)
        return TranslationResult(
            requestId = json.getString("request_id"),
            operation = json.optString("operation").takeIf { it.isNotEmpty() && it != "null" },
            sourceLanguage = json.getString("source_language"),
            targetLanguage = json.getString("target_language"),
            outputScript = json.getString("output_script"),
            translatedText = json.getString("translated_text"),
            provider = json.optString("provider", "sarvam:mayura:v1")
        )
    }

    fun transliterate(
        text: String,
        sourceLanguage: LanguageCode,
        targetLanguage: LanguageCode = sourceLanguage,
        targetScript: OutputScript = OutputScript.ROMAN,
        spokenForm: Boolean = false
    ): TransliterationResult {
        val payload = JSONObject().apply {
            put("text", text)
            put("source_language", sourceLanguage.code)
            put("target_language", targetLanguage.code)
            put("target_script", targetScript.value)
            put("spoken_form", spokenForm)
        }
        val req = authorizedBuilder(ApiRoutes.TRANSLITERATIONS)
            .post(payload.toString().toRequestBody(jsonMedia))
            .build()
        val json = executeJson(req)
        return TransliterationResult(
            requestId = json.getString("request_id"),
            operation = json.optString("operation").takeIf { it.isNotEmpty() && it != "null" },
            sourceLanguage = json.getString("source_language"),
            targetLanguage = json.getString("target_language"),
            outputScript = json.optString("output_script", targetScript.value),
            transliteratedText = json.getString("transliterated_text"),
            provider = json.optString("provider", "sarvam:transliterate")
        )
    }

    fun transcribeWav(
        wavFile: File,
        sourceLanguage: LanguageCode,
        targetLanguage: LanguageCode,
        outputScript: OutputScript,
        jobId: String,
        idempotencyKey: String
    ): TranscriptionResult {
        val body = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart("source_language", sourceLanguage.code)
            .addFormDataPart("target_language", targetLanguage.code)
            .addFormDataPart("output_script", outputScript.value)
            .addFormDataPart("job_id", jobId)
            .addFormDataPart(
                "file",
                wavFile.name,
                wavFile.asRequestBody("audio/wav".toMediaType())
            )
            .build()

        val req = authorizedBuilder(ApiRoutes.TRANSCRIPTIONS)
            .header("Idempotency-Key", idempotencyKey)
            .post(body)
            .build()

        val json = executeJson(req)
        return TranscriptionResult(
            jobId = json.getString("job_id"),
            requestId = json.getString("request_id"),
            status = parseStatus(json.getString("status")),
            operation = json.optString("operation").takeIf { it.isNotEmpty() && it != "null" },
            sourceLanguage = json.getString("source_language"),
            targetLanguage = json.getString("target_language"),
            outputScript = json.getString("output_script"),
            rawTranscript = json.optString("raw_transcript").takeIf { it.isNotEmpty() && it != "null" },
            intermediateText = json.optString("intermediate_text").takeIf { it.isNotEmpty() && it != "null" },
            processedText = json.optString("processed_text").takeIf { it.isNotEmpty() && it != "null" },
            durationMs = json.optLong("duration_ms", 0L),
            errorCode = json.optString("error_code").takeIf { it.isNotEmpty() && it != "null" },
            errorMessage = json.optString("error_message").takeIf { it.isNotEmpty() && it != "null" }
        )
    }

    fun cancelTranscription(jobId: String) {
        cancelActiveRequest()
        val req = authorizedBuilder("${ApiRoutes.TRANSCRIPTIONS}/$jobId/cancel")
            .post("".toRequestBody(jsonMedia))
            .build()
        executeJson(req)
    }

    private fun authorizedBuilder(path: String): Request.Builder {
        val jwt = authProvider.currentJwt()
            ?: throw ApiException(401, "UNAUTHENTICATED", "Sign in required before calling Dwani API.")
        return Request.Builder()
            .url("$cleanBase$path")
            .header("Authorization", "Bearer $jwt")
    }

    private fun executeJson(request: Request): JSONObject {
        val call = httpClient.newCall(request)
        activeCall = call
        try {
            call.execute().use { response ->
                val raw = response.body?.string().orEmpty()
                if (!response.isSuccessful) {
                    val err = runCatching { JSONObject(raw).optJSONObject("detail") }.getOrNull()
                    val code = err?.optString("code")?.takeIf { it.isNotEmpty() } ?: "HTTP_${response.code}"
                    val msg = err?.optString("message")?.takeIf { it.isNotEmpty() }
                        ?: "Request failed with HTTP ${response.code}"
                    throw ApiException(response.code, code, msg)
                }
                return if (raw.isBlank()) JSONObject() else JSONObject(raw)
            }
        } finally {
            if (activeCall === call) {
                activeCall = null
            }
        }
    }

    private fun parseLanguage(code: String): LanguageCode =
        LanguageCode.entries.firstOrNull { it.code == code } ?: LanguageCode.TE_IN

    private fun parseStatus(value: String): ProcessingStatus =
        ProcessingStatus.entries.firstOrNull { it.value == value } ?: ProcessingStatus.FAILED
}
