package com.hyperflow.dwani

import com.hyperflow.dwani.data.LanguageCode
import com.hyperflow.dwani.data.ProcessingStatus
import org.junit.Assert.assertEquals
import org.junit.Test

class ApiContractsTest {
    @Test
    fun supportsExactlySixLanguages() {
        assertEquals(
            listOf("te-IN", "hi-IN", "ta-IN", "kn-IN", "ml-IN", "en-IN"),
            LanguageCode.entries.map { it.code }
        )
    }

    @Test
    fun includesAllProcessingStatuses() {
        assertEquals(7, ProcessingStatus.entries.size)
    }
}
