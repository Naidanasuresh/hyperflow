pub mod audio_cleanup;

use std::sync::{Arc, Mutex};
use tauri::Manager;

use audio_cleanup::RecordingCleanupTracker;

pub struct AppState {
    pub cleanup_tracker: Arc<Mutex<RecordingCleanupTracker>>,
}

/// Ensures the main window is shown and focused, preventing stale hidden-HUD
/// single-instance deadlocks.
pub fn focus_or_recreate_main(app: &tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.unminimize();
        let _ = window.show();
        let _ = window.set_focus();
    } else if let Some(config) = app.config().app.windows.first().cloned() {
        let _ = tauri::WebviewWindowBuilder::from_config(app, &config).and_then(|b| b.build());
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let tracker = Arc::new(Mutex::new(RecordingCleanupTracker::default()));
    let startup_dir = std::env::temp_dir().join("hyperflow-dwani-audio");
    if let Ok(guard) = tracker.lock() {
        let _ = guard.cleanup_stale_recordings(&startup_dir);
    }

    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            focus_or_recreate_main(app);
        }))
        .manage(AppState {
            cleanup_tracker: tracker,
        })
        .on_window_event(|window, event| {
            if window.label() == "main" {
                if let tauri::WindowEvent::CloseRequested { .. } = event {
                    // Close any auxiliary HUD window so the process never stays orphaned.
                    if let Some(hud) = window.app_handle().get_webview_window("hud") {
                        let _ = hud.close();
                    }
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Dwani desktop application");
}
