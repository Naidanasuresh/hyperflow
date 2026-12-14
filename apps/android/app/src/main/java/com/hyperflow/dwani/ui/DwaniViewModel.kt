package com.hyperflow.dwani.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.hyperflow.dwani.audio.AudioRecorder
import com.hyperflow.dwani.data.ApiException
import com.hyperflow.dwani.data.DwaniApiClient
import com.hyperflow.dwani.data.LanguageCode
import com.hyperflow.dwani.data.OutputScript
import com.hyperflow.dwani.data.ProcessingStatus
import com.hyperflow.dwani.data.UsageSummary
import com.hyperflow.dwani.data.UserSettings
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.File
import java.util.UUID

data class DwaniUiState(
    val hasMicPermission: Boolean = false,
    val cloudAudioConsent: Boolean = false,
    val sourceLanguage: LanguageCode = LanguageCode.TE_IN,
    val targetLanguage: LanguageCode = LanguageCode.TE_IN,
    val outputScript: OutputScript = OutputScript.NATIVE,
    val status: ProcessingStatus = ProcessingStatus.QUEUED,
    val isBusy: Boolean = false,
    val rawTranscript: String = "",
    val processedText: String = "",
    val errorMessage: String? = null,
    val usageSummary: UsageSummary? = null,
    val activeJobId: String? = null
)

class DwaniViewModel(
    private val apiClient: DwaniApiClient,
    private val recorder: AudioRecorder
) : ViewModel() {

    private val _state = MutableStateFlow(DwaniUiState())
    val state: StateFlow<DwaniUiState> = _state.asStateFlow()
    private var lastWavFile: File? = null

    fun onPermissionUpdated(granted: Boolean) {
        _state.update { it.copy(hasMicPermission = granted) }
    }

    fun acceptConsent() {
        _state.update { it.copy(cloudAudioConsent = true, errorMessage = null) }
        viewModelScope.launch(Dispatchers.IO) {
            runCatching {
                apiClient.updateSettings(
                    UserSettings(
                        defaultSourceLanguage = _state.value.sourceLanguage,
                        defaultTargetLanguage = _state.value.targetLanguage,
                        defaultOutputScript = _state.value.outputScript,
                        cloudAudioConsent = true
                    )
                )
            }
        }
    }

    fun selectSourceLanguage(lang: LanguageCode) {
        _state.update { it.copy(sourceLanguage = lang) }
    }

    fun selectTargetLanguage(lang: LanguageCode) {
        _state.update { it.copy(targetLanguage = lang) }
    }

    fun selectOutputScript(script: OutputScript) {
        _state.update { it.copy(outputScript = script) }
    }

    fun startRecording(cacheDir: File) {
        val current = _state.value
        if (!current.hasMicPermission) {
            _state.update { it.copy(errorMessage = "Microphone permission is required.") }
            return
        }
        if (!current.cloudAudioConsent) {
            _state.update { it.copy(errorMessage = "Please accept cloud audio consent first.") }
            return
        }
        lastWavFile?.let { if (it.exists()) it.delete() }
        lastWavFile = null
        runCatching {
            recorder.start(cacheDir)
        }.onSuccess {
            _state.update {
                it.copy(
                    status = ProcessingStatus.RECORDING,
                    errorMessage = null,
                    activeJobId = UUID.randomUUID().toString()
                )
            }
        }.onFailure { err ->
            _state.update {
                it.copy(
                    status = ProcessingStatus.FAILED,
                    errorMessage = err.message ?: "Unable to start recording."
                )
            }
        }
    }

    fun stopAndTranscribe() {
        val wavFile = recorder.stop() ?: return
        lastWavFile = wavFile
        val jobId = _state.value.activeJobId ?: UUID.randomUUID().toString()
        submitAudio(wavFile, jobId)
    }

    fun retryLast() {
        val wavFile = lastWavFile ?: return
        if (!wavFile.exists()) {
            _state.update { it.copy(errorMessage = "No recording available to retry.") }
            return
        }
        submitAudio(wavFile, UUID.randomUUID().toString())
    }

    fun cancelActive() {
        val jobId = _state.value.activeJobId
        recorder.cancel()
        lastWavFile?.let { if (it.exists()) it.delete() }
        lastWavFile = null
        apiClient.cancelActiveRequest()
        if (jobId != null) {
            viewModelScope.launch(Dispatchers.IO) {
                runCatching { apiClient.cancelTranscription(jobId) }
            }
        }
        _state.update {
            it.copy(
                status = ProcessingStatus.CANCELLED,
                isBusy = false,
                activeJobId = null
            )
        }
    }

    fun refreshUsage() {
        viewModelScope.launch(Dispatchers.IO) {
            runCatching { apiClient.getUsage() }
                .onSuccess { summary -> _state.update { it.copy(usageSummary = summary) } }
                .onFailure { err -> _state.update { it.copy(errorMessage = err.message) } }
        }
    }

    private fun submitAudio(wavFile: File, jobId: String) {
        val snap = _state.value
        _state.update {
            it.copy(status = ProcessingStatus.UPLOADING, isBusy = true, errorMessage = null)
        }
        viewModelScope.launch(Dispatchers.IO) {
            try {
                val res = apiClient.transcribeWav(
                    wavFile = wavFile,
                    sourceLanguage = snap.sourceLanguage,
                    targetLanguage = snap.targetLanguage,
                    outputScript = snap.outputScript,
                    jobId = jobId,
                    idempotencyKey = jobId
                )
                wavFile.delete()
                _state.update {
                    it.copy(
                        status = res.status,
                        isBusy = false,
                        rawTranscript = res.rawTranscript.orEmpty(),
                        processedText = res.processedText.orEmpty(),
                        errorMessage = res.errorMessage,
                        activeJobId = null
                    )
                }
            } catch (exc: ApiException) {
                _state.update {
                    it.copy(
                        status = ProcessingStatus.FAILED,
                        isBusy = false,
                        errorMessage = "${exc.code}: ${exc.message}"
                    )
                }
            } catch (exc: Exception) {
                _state.update {
                    it.copy(
                        status = ProcessingStatus.FAILED,
                        isBusy = false,
                        errorMessage = exc.message ?: "Transcription failed."
                    )
                }
            }
        }
    }
}
