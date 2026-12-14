package com.hyperflow.dwani.ui

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.hyperflow.dwani.audio.RecordingForegroundService
import com.hyperflow.dwani.data.LanguageCode
import com.hyperflow.dwani.data.OutputScript
import com.hyperflow.dwani.data.ProcessingStatus

private enum class ScreenTab { RECORDER, SETTINGS }

@Composable
fun DwaniApp(viewModel: DwaniViewModel) {
    val context = LocalContext.current
    val state by viewModel.state.collectAsState()
    var activeTab by remember { mutableStateOf(ScreenTab.RECORDER) }

    val micPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        viewModel.onPermissionUpdated(granted)
    }

    LaunchedEffect(Unit) {
        val granted = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.RECORD_AUDIO
        ) == PackageManager.PERMISSION_GRANTED
        viewModel.onPermissionUpdated(granted)
    }

    Scaffold(
        bottomBar = {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(12.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                OutlinedButton(
                    onClick = { activeTab = ScreenTab.RECORDER },
                    modifier = Modifier.weight(1f)
                ) { Text("Recorder") }
                OutlinedButton(
                    onClick = {
                        activeTab = ScreenTab.SETTINGS
                        viewModel.refreshUsage()
                    },
                    modifier = Modifier.weight(1f)
                ) { Text("Settings & Usage") }
            }
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text("Dwani by Hyperflow", style = MaterialTheme.typography.headlineSmall)

            if (!state.cloudAudioConsent || !state.hasMicPermission) {
                OnboardingConsentCard(
                    hasMicPermission = state.hasMicPermission,
                    hasConsent = state.cloudAudioConsent,
                    onRequestMic = { micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO) },
                    onAcceptConsent = { viewModel.acceptConsent() }
                )
            } else if (activeTab == ScreenTab.RECORDER) {
                RecorderScreen(
                    state = state,
                    onSelectSource = viewModel::selectSourceLanguage,
                    onSelectTarget = viewModel::selectTargetLanguage,
                    onSelectScript = viewModel::selectOutputScript,
                    onStart = {
                        ContextCompat.startForegroundService(
                            context,
                            Intent(context, RecordingForegroundService::class.java)
                        )
                        viewModel.startRecording(context.cacheDir)
                    },
                    onStop = {
                        context.startService(
                            Intent(context, RecordingForegroundService::class.java).apply {
                                action = RecordingForegroundService.ACTION_STOP
                            }
                        )
                        viewModel.stopAndTranscribe()
                    },
                    onCancel = {
                        context.startService(
                            Intent(context, RecordingForegroundService::class.java).apply {
                                action = RecordingForegroundService.ACTION_STOP
                            }
                        )
                        viewModel.cancelActive()
                    },
                    onRetry = viewModel::retryLast
                )
            } else {
                SettingsUsageScreen(state = state, onRefreshUsage = viewModel::refreshUsage)
            }
        }
    }
}

@Composable
private fun OnboardingConsentCard(
    hasMicPermission: Boolean,
    hasConsent: Boolean,
    onRequestMic: () -> Unit,
    onAcceptConsent: () -> Unit
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text("Setup & Privacy Consent", style = MaterialTheme.typography.titleMedium)
            Text(
                "Audio is transmitted securely through Hyperflow's backend to Sarvam AI for " +
                    "speech recognition and is not retained by default."
            )
            if (!hasMicPermission) {
                Button(onClick = onRequestMic) { Text("Grant Microphone Permission") }
            }
            if (!hasConsent) {
                Button(onClick = onAcceptConsent) { Text("Accept Cloud Audio Processing") }
            }
        }
    }
}

@Composable
private fun RecorderScreen(
    state: DwaniUiState,
    onSelectSource: (LanguageCode) -> Unit,
    onSelectTarget: (LanguageCode) -> Unit,
    onSelectScript: (OutputScript) -> Unit,
    onStart: () -> Unit,
    onStop: () -> Unit,
    onCancel: () -> Unit,
    onRetry: () -> Unit
) {
    Text("Source Language", style = MaterialTheme.typography.labelLarge)
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        LanguageCode.entries.take(3).forEach { lang ->
            FilterChip(
                selected = state.sourceLanguage == lang,
                onClick = { onSelectSource(lang) },
                label = { Text(lang.displayName) }
            )
        }
    }
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        LanguageCode.entries.drop(3).forEach { lang ->
            FilterChip(
                selected = state.sourceLanguage == lang,
                onClick = { onSelectSource(lang) },
                label = { Text(lang.displayName) }
            )
        }
    }

    Text("Target & Script (${state.targetLanguage.code} / ${state.outputScript.value})")
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        OutputScript.entries.forEach { script ->
            FilterChip(
                selected = state.outputScript == script,
                onClick = { onSelectScript(script) },
                label = { Text(script.value) }
            )
        }
        OutlinedButton(onClick = { onSelectTarget(LanguageCode.EN_IN) }) {
            Text("Target: English")
        }
    }

    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (state.status == ProcessingStatus.RECORDING) {
            Button(onClick = onStop) { Text("Stop & Transcribe") }
            OutlinedButton(onClick = onCancel) { Text("Cancel") }
        } else {
            Button(onClick = onStart, enabled = !state.isBusy) { Text("Record") }
            if (state.isBusy) {
                OutlinedButton(onClick = onCancel) { Text("Cancel") }
            }
        }
    }

    if (state.isBusy) {
        CircularProgressIndicator()
    }
    state.errorMessage?.let { msg ->
        Text(msg, color = MaterialTheme.colorScheme.error)
        OutlinedButton(onClick = onRetry) { Text("Retry") }
    }
    if (state.processedText.isNotBlank()) {
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp)) {
                Text("Result", style = MaterialTheme.typography.labelMedium)
                Text(state.processedText)
            }
        }
    }
}

@Composable
private fun SettingsUsageScreen(state: DwaniUiState, onRefreshUsage: () -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text("Usage & Plan", style = MaterialTheme.typography.titleMedium)
            val usage = state.usageSummary
            if (usage == null) {
                Text("No usage loaded yet.")
            } else {
                Text("Plan: ${usage.planId} (Live billing: ${usage.liveBillingEnabled})")
                Text("Used: ${usage.usedMs} ms / Quota: ${usage.monthlyQuotaMs} ms")
            }
            OutlinedButton(onClick = onRefreshUsage) { Text("Refresh Usage") }
        }
    }
}
