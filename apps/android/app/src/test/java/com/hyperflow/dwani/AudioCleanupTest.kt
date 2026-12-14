package com.hyperflow.dwani

import com.hyperflow.dwani.audio.PcmWavAudioRecorder
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files

class AudioCleanupTest {
    @Test
    fun cleanupStaleRecordingsRemovesOnlyRecWavFiles() {
        val dir = Files.createTempDirectory("dwani-cache-test").toFile()
        try {
            val stale1 = dir.resolve("rec-1.wav").apply { writeBytes(byteArrayOf(1, 2, 3)) }
            val stale2 = dir.resolve("rec-2.wav").apply { writeBytes(byteArrayOf(4, 5, 6)) }
            val keep = dir.resolve("other.txt").apply { writeText("keep") }

            val removed = PcmWavAudioRecorder.cleanupStaleRecordings(dir)
            assertEquals(2, removed)
            assertFalse(stale1.exists())
            assertFalse(stale2.exists())
            assertTrue(keep.exists())
        } finally {
            dir.deleteRecursively()
        }
    }
}
