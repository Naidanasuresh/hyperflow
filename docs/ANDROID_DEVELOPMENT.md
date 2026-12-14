# Android Development Guide (`apps/android`)

## Architecture

- **UI:** Kotlin + Jetpack Compose (`MainActivity.kt`, `ui/DwaniApp.kt`, `ui/DwaniViewModel.kt`)
- **Networking:** OkHttp (`data/DwaniApiClient.kt`) talking exclusively to Hyperflow's `/v1/*` backend API with `Authorization: Bearer <jwt>` and `Idempotency-Key`.
- **Audio Capture:** `PcmWavAudioRecorder` (`audio/AudioRecorder.kt`) capturing 16 kHz mono 16-bit PCM WAV up to 30 seconds, paired with `RecordingForegroundService` (`foregroundServiceType="microphone"`).
- **No Local AI:** Android never embeds Sarvam API keys or local ASR/NMT models.

## Platform Constraints

- Android background microphone recording requires an active `microphone` foreground service and `RECORD_AUDIO` + `POST_NOTIFICATIONS` permissions.
- Global text insertion into arbitrary third-party apps is restricted by Android security policies; Android supports copy/share workflows rather than unrestricted global keystroke injection.

## Current Build Blocker

- **Missing Toolchain:** `java` (JDK 17+) and Android SDK / `adb` are not installed on this Windows host, so Gradle compilation and emulator/device tests have not been executed yet.
