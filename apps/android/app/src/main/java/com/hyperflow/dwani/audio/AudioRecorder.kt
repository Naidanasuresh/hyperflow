package com.hyperflow.dwani.audio

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import java.io.File
import java.io.FileOutputStream
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean

interface AudioRecorder {
    fun start(cacheDir: File): File
    fun stop(): File?
    fun cancel()
}

/**
 * Captures 16 kHz mono 16-bit PCM WAV recordings up to 30 seconds.
 * Temp files use `rec-<id>.wav` and are deleted immediately on cancel or upload completion.
 */
class PcmWavAudioRecorder : AudioRecorder {
    private val sampleRate = 16_000
    private val maxDurationMs = 30_000L
    private val isRecording = AtomicBoolean(false)
    private var recorder: AudioRecord? = null
    private var workerThread: Thread? = null
    private var currentFile: File? = null

    @SuppressLint("MissingPermission")
    override fun start(cacheDir: File): File {
        if (!isRecording.compareAndSet(false, true)) {
            throw IllegalStateException("Recording already active")
        }
        val minBuf = AudioRecord.getMinBufferSize(
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT
        ).coerceAtLeast(4096)

        val audioRecord = AudioRecord(
            MediaRecorder.AudioSource.MIC,
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            minBuf * 2
        )
        if (audioRecord.state != AudioRecord.STATE_INITIALIZED) {
            isRecording.set(false)
            audioRecord.release()
            throw IllegalStateException("Microphone failed to initialize")
        }

        val outFile = File(cacheDir, "rec-${UUID.randomUUID()}.wav")
        currentFile = outFile
        recorder = audioRecord
        audioRecord.startRecording()

        workerThread = Thread({
            val startedAt = System.currentTimeMillis()
            val buffer = ByteArray(minBuf)
            var totalBytes = 0L
            FileOutputStream(outFile).use { fos ->
                fos.write(ByteArray(44)) // Reserve WAV header
                while (isRecording.get()) {
                    if (System.currentTimeMillis() - startedAt >= maxDurationMs) {
                        isRecording.set(false)
                        break
                    }
                    val read = audioRecord.read(buffer, 0, buffer.size)
                    if (read > 0) {
                        fos.write(buffer, 0, read)
                        totalBytes += read
                    }
                }
            }
            writeWavHeader(outFile, totalBytes, sampleRate)
        }, "dwani-pcm-recorder").apply { start() }

        return outFile
    }

    override fun stop(): File? {
        if (!isRecording.compareAndSet(true, false)) {
            return null
        }
        runCatching { recorder?.stop() }
        runCatching { workerThread?.join(2000) }
        runCatching { recorder?.release() }
        recorder = null
        workerThread = null
        return currentFile
    }

    override fun cancel() {
        isRecording.set(false)
        runCatching { recorder?.stop() }
        runCatching { workerThread?.join(2000) }
        runCatching { recorder?.release() }
        recorder = null
        workerThread = null
        currentFile?.let { file ->
            if (file.exists()) file.delete()
        }
        currentFile = null
    }

    private fun writeWavHeader(file: File, pcmDataBytes: Long, rate: Int) {
        if (!file.exists()) return
        val totalDataLen = pcmDataBytes + 36
        val byteRate = rate * 2L
        val header = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN).apply {
            put("RIFF".toByteArray(Charsets.US_ASCII))
            putInt(totalDataLen.toInt())
            put("WAVE".toByteArray(Charsets.US_ASCII))
            put("fmt ".toByteArray(Charsets.US_ASCII))
            putInt(16) // PCM chunk size
            putShort(1) // PCM format
            putShort(1) // Mono
            putInt(rate)
            putInt(byteRate.toInt())
            putShort(2) // Block align
            putShort(16) // Bits per sample
            put("data".toByteArray(Charsets.US_ASCII))
            putInt(pcmDataBytes.toInt())
        }.array()
        RandomAccessFile(file, "rw").use { raf ->
            raf.seek(0)
            raf.write(header)
        }
    }

    companion object {
        fun cleanupStaleRecordings(cacheDir: File): Int {
            val files = cacheDir.listFiles() ?: return 0
            var removed = 0
            for (file in files) {
                if (file.isFile && file.name.startsWith("rec-") && file.name.endsWith(".wav")) {
                    if (file.delete()) removed++
                }
            }
            return removed
        }
    }
}
