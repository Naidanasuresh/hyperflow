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
}
