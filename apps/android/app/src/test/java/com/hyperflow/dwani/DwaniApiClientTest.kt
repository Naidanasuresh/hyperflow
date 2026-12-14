package com.hyperflow.dwani

import com.hyperflow.dwani.data.ApiException
import com.hyperflow.dwani.data.DwaniApiClient
import com.hyperflow.dwani.data.InMemoryAuthSessionStore
import com.hyperflow.dwani.data.LanguageCode
import com.hyperflow.dwani.data.OutputScript
import com.hyperflow.dwani.data.ProcessingStatus
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Test
import java.io.File

class DwaniApiClientTest {
    @Test
    fun unauthenticatedClientThrows401BeforeNetwork() {
        val client = DwaniApiClient("http://localhost:8787", InMemoryAuthSessionStore(null))
        try {
            client.getUsage()
            fail("Expected ApiException")
        } catch (exc: ApiException) {
            assertEquals(401, exc.statusCode)
            assertEquals("UNAUTHENTICATED", exc.code)
        }
    }

    @Test
    fun transcribeWavParsesCompletedResponseAndSendsIdempotencyHeader() {
        val server = MockWebServer()
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "job_id": "job-1",
                      "request_id": "req-1",
                      "status": "completed",
                      "operation": "identity",
                      "source_language": "te-IN",
                      "target_language": "te-IN",
                      "output_script": "native",
                      "raw_transcript": "నమస్కారం",
                      "processed_text": "నమస్కారం",
                      "duration_ms": 500
                    }
                    """.trimIndent()
                )
        )
        server.start()
        try {
            val wav = File.createTempFile("rec-test", ".wav").apply {
                writeBytes(byteArrayOf(82, 73, 70, 70))
                deleteOnExit()
            }
            val client = DwaniApiClient(
                server.url("/").toString(),
                InMemoryAuthSessionStore("test-jwt")
            )
            val result = client.transcribeWav(
                wavFile = wav,
                sourceLanguage = LanguageCode.TE_IN,
                targetLanguage = LanguageCode.TE_IN,
                outputScript = OutputScript.NATIVE,
                jobId = "job-1",
                idempotencyKey = "idem-1"
            )
            assertEquals(ProcessingStatus.COMPLETED, result.status)
            assertEquals("నమస్కారం", result.processedText)
            val recorded = server.takeRequest()
            assertEquals("Bearer test-jwt", recorded.getHeader("Authorization"))
            assertEquals("idem-1", recorded.getHeader("Idempotency-Key"))
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun translateAndTransliterateMatchBackendContracts() {
        val server = MockWebServer()
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "request_id": "req-tl",
                  "operation": "translate",
                  "source_language": "te-IN",
                  "target_language": "hi-IN",
                  "output_script": "native",
                  "translated_text": "नमस्ते",
                  "provider": "sarvam:mayura:v1"
                }
                """.trimIndent()
            )
        )
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "request_id": "req-tr",
                  "operation": "transliterate",
                  "source_language": "te-IN",
                  "target_language": "te-IN",
                  "output_script": "roman",
                  "transliterated_text": "namaskaram",
                  "provider": "sarvam:transliterate"
                }
                """.trimIndent()
            )
        )
        server.start()
        try {
            val client = DwaniApiClient(
                server.url("/").toString(),
                InMemoryAuthSessionStore("test-jwt")
            )
            val tl = client.translate("నమస్కారం", LanguageCode.TE_IN, LanguageCode.HI_IN)
            assertEquals("नमस्ते", tl.translatedText)
            assertEquals("translate", tl.operation)

            val tr = client.transliterate("నమస్కారం", LanguageCode.TE_IN)
            assertEquals("namaskaram", tr.transliteratedText)
            assertEquals("roman", tr.outputScript)
        } finally {
            server.shutdown()
        }
    }
}
