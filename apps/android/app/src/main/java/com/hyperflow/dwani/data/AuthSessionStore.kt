package com.hyperflow.dwani.data

/**
 * Holds the Appwrite user JWT obtained after Appwrite session authentication.
 * No server secrets or Sarvam API keys are ever stored on Android.
 */
interface AuthSessionProvider {
    fun currentJwt(): String?
    fun updateJwt(jwt: String?)
}

class InMemoryAuthSessionStore(initialJwt: String? = null) : AuthSessionProvider {
    @Volatile
    private var jwt: String? = initialJwt

    override fun currentJwt(): String? = jwt

    override fun updateJwt(jwt: String?) {
        this.jwt = jwt?.trim()?.takeIf { it.isNotEmpty() }
    }
}
