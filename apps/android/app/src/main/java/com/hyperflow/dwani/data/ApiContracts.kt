package com.hyperflow.dwani.data

enum class LanguageCode(val code: String, val displayName: String, val romanLabel: String) {
    TE_IN("te-IN", "Telugu", "Tenglish"),
    HI_IN("hi-IN", "Hindi", "Hinglish"),
    TA_IN("ta-IN", "Tamil", "Tanglish"),
    KN_IN("kn-IN", "Kannada", "Kanglish"),
    ML_IN("ml-IN", "Malayalam", "Malayamish"),
    EN_IN("en-IN", "English", "English")
}

enum class OutputScript(val value: String) {
    NATIVE("native"),
    ROMAN("roman")
}

enum class TranslationMode(val value: String) {
    FORMAL("formal"),
    MODERN_COLLOQUIAL("modern-colloquial"),
    CLASSIC_COLLOQUIAL("classic-colloquial"),
    CODE_MIXED("code-mixed")
}

enum class ProcessingStatus(val value: String) {
    QUEUED("queued"),
    RECORDING("recording"),
    UPLOADING("uploading"),
    PROCESSING("processing"),
    COMPLETED("completed"),
    FAILED("failed"),
    CANCELLED("cancelled")
}

object ApiRoutes {
    const val HEALTH = "/health"
    const val READY = "/ready"
    const val AUTH_SESSION = "/v1/auth/session"
    const val LANGUAGES = "/v1/languages"
    const val SETTINGS = "/v1/settings"
    const val USAGE = "/v1/usage"
    const val TRANSCRIPTIONS = "/v1/transcriptions"
    const val TRANSLATIONS = "/v1/translations"
    const val TRANSLITERATIONS = "/v1/transliterations"
}

data class UserSettings(
    val defaultSourceLanguage: LanguageCode = LanguageCode.TE_IN,
    val defaultTargetLanguage: LanguageCode = LanguageCode.TE_IN,
    val defaultOutputScript: OutputScript = OutputScript.NATIVE,
    val cloudAudioConsent: Boolean = false
)

data class UsageSummary(
    val userId: String,
    val liveBillingEnabled: Boolean,
    val planId: String,
    val monthlyQuotaMs: Long,
    val usedMs: Long,
    val reservedMs: Long,
    val remainingMs: Long
)

data class TranscriptionResult(
    val jobId: String,
    val requestId: String,
    val status: ProcessingStatus,
    val operation: String? = null,
    val sourceLanguage: String,
    val targetLanguage: String,
    val outputScript: String,
    val rawTranscript: String?,
    val intermediateText: String? = null,
    val processedText: String?,
    val durationMs: Long,
    val errorCode: String? = null,
    val errorMessage: String? = null
)

data class TranslationResult(
    val requestId: String,
    val operation: String? = null,
    val sourceLanguage: String,
    val targetLanguage: String,
    val outputScript: String,
    val translatedText: String,
    val provider: String
)

data class TransliterationResult(
    val requestId: String,
    val operation: String? = null,
    val sourceLanguage: String,
    val targetLanguage: String,
    val outputScript: String,
    val transliteratedText: String,
    val provider: String
)

class ApiException(
    val statusCode: Int,
    val code: String,
    override val message: String
) : Exception(message)
