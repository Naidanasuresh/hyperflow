# Android Development Guide (`apps/android`)

## Architecture

- **UI:** Kotlin + Jetpack Compose (`MainActivity.kt`, `ui/DwaniApp.kt`, `ui/DwaniViewModel.kt`)
- **Networking:** OkHttp (`data/DwaniApiClient.kt`) talking exclusively to Hyperflow's `/v1/*` backend API with `Authorization: Bearer <jwt>` and `Idempotency-Key`.
- **Audio Capture:** `PcmWavAudioRecorder` (`audio/AudioRecorder.kt`) capturing 16 kHz mono 16-bit PCM WAV up to 30 seconds, paired with `RecordingForegroundService` (`foregroundServiceType="microphone"`).
- **No Local AI:** Android never embeds Sarvam API keys or local ASR/NMT models.

## Configured Toolchain

- **JDK:** Microsoft OpenJDK `17.0.21.1+2` LTS
- **Android SDK:** `platforms;android-35`, `build-tools;35.0.0`, `platform-tools` (`adb` 1.0.41)
- **Gradle / AGP / Kotlin:** Gradle `8.11.1` wrapper (`gradlew.bat`), AGP `8.8.0`, Kotlin `2.1.10`

## Verification Commands

```powershell
cd apps/android
.\gradlew.bat assembleDebug test lint --no-daemon
```

## Platform Constraints & Remaining Runtime Verification

- Android background microphone recording requires an active `microphone` foreground service and `RECORD_AUDIO` + `POST_NOTIFICATIONS` permissions.
- Global text insertion into arbitrary third-party apps is restricted by Android security policies; Android supports copy/share workflows rather than unrestricted global keystroke injection.
- **Runtime/Device Testing:** `adb devices` currently shows no attached physical device or emulator, so on-device microphone capture, foreground service, and background/foreground lifecycle tests remain pending until a device or emulator is connected.
