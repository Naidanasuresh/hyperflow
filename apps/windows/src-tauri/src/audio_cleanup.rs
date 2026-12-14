use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Default)]
pub struct RecordingCleanupTracker {
    active_paths: HashSet<PathBuf>,
}

impl RecordingCleanupTracker {
    pub fn register_active(&mut self, path: &Path) {
        self.active_paths.insert(path.to_path_buf());
    }

    pub fn release_active(&mut self, path: &Path) {
        self.active_paths.remove(path);
    }

    /// Release builds must never retain temporary `rec-*.wav` files.
    pub fn should_retain_debug(&self, is_release: bool, retain_debug_requested: bool) -> bool {
        !is_release && retain_debug_requested
    }

    pub fn cleanup_file(
        &mut self,
        path: &Path,
        is_release: bool,
        retain_debug_requested: bool,
    ) -> bool {
        self.release_active(path);
        if self.should_retain_debug(is_release, retain_debug_requested) {
            return false;
        }
        if path.exists() && path.is_file() {
            fs::remove_file(path).is_ok()
        } else {
            false
        }
    }

    /// Removes stale `rec-*.wav` files at startup without deleting active recordings.
    pub fn cleanup_stale_recordings(&self, dir: &Path) -> usize {
        if !dir.exists() {
            return 0;
        }
        let Ok(entries) = fs::read_dir(dir) else {
            return 0;
        };
        let mut removed = 0;
        for entry in entries.flatten() {
            let path = entry.path();
            if !path.is_file() {
                continue;
            }
            let Some(name) = path.file_name().and_then(|n| n.to_str()) else {
                continue;
            };
            if name.starts_with("rec-") && name.ends_with(".wav") && !self.active_paths.contains(&path)
            {
                if fs::remove_file(&path).is_ok() {
                    removed += 1;
                }
            }
        }
        removed
    }
}

#[cfg(test)]
mod tests {
    use super::RecordingCleanupTracker;
    use std::fs;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn unique_temp_dir() -> std::path::PathBuf {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let dir = std::env::temp_dir().join(format!("hf-dwani-rust-test-{nanos}"));
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn startup_cleanup_removes_stale_and_preserves_active() {
        let dir = unique_temp_dir();
        let stale = dir.join("rec-stale.wav");
        let active = dir.join("rec-active.wav");
        let other = dir.join("notes.txt");

        fs::write(&stale, b"RIFF").unwrap();
        fs::write(&active, b"RIFF").unwrap();
        fs::write(&other, b"keep").unwrap();

        let mut tracker = RecordingCleanupTracker::default();
        tracker.register_active(&active);

        let removed = tracker.cleanup_stale_recordings(&dir);
        assert_eq!(removed, 1);
        assert!(!stale.exists());
        assert!(active.exists());
        assert!(other.exists());

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn release_build_never_retains_recordings() {
        let dir = unique_temp_dir();
        let rec = dir.join("rec-job1.wav");
        fs::write(&rec, b"RIFF").unwrap();

        let mut tracker = RecordingCleanupTracker::default();
        tracker.register_active(&rec);

        let deleted = tracker.cleanup_file(&rec, true, true);
        assert!(deleted);
        assert!(!rec.exists());

        let _ = fs::remove_dir_all(&dir);
    }
}
