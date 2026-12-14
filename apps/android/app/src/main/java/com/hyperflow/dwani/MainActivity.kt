package com.hyperflow.dwani

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import com.hyperflow.dwani.audio.PcmWavAudioRecorder
import com.hyperflow.dwani.data.DwaniApiClient
import com.hyperflow.dwani.data.InMemoryAuthSessionStore
import com.hyperflow.dwani.ui.DwaniApp
import com.hyperflow.dwani.ui.DwaniViewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        PcmWavAudioRecorder.cleanupStaleRecordings(cacheDir)
        val authStore = InMemoryAuthSessionStore()
        val apiClient = DwaniApiClient(
            baseUrl = "http://10.0.2.2:8787",
            authProvider = authStore
        )
        val viewModel = DwaniViewModel(
            apiClient = apiClient,
            recorder = PcmWavAudioRecorder()
        )
        setContent {
            MaterialTheme {
                Surface {
                    DwaniApp(viewModel = viewModel)
                }
            }
        }
    }
}
