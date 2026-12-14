# Language Evaluation & Mock Benchmark Methodology

## Evaluation Corpus (`apps/api/tests/eval/corpus_v1.json`)

- **Total Cases:** `108` structured cases across all 6 primary languages and all 36 `(source, target)` pairs.
- **Operations Covered:** `identity`, `transliterate`, `translate`, `translate_and_transliterate`.
- **Phenomena Covered:** Simple everyday speech, questions, negative commands, past/present/future tense, gender and number distinctions, names/places/dates/numbers, English loanwords, Telugu-English code-switching, and old `Dwani` regression scenarios (Tamil → Hindi Roman drift, Telugu → Kannada/Tamil meaning guard).
- **Human Review Status:** Every `expected_output` is explicitly marked `PENDING_HUMAN_REVIEW`. No unverified translations are labeled as human-verified.

## Mock Benchmark (`apps/api/tests/test_language_matrix_eval.py`)

Because `SARVAM_LIVE_ENABLED=false` in automated testing (zero live Sarvam credits consumed), the Phase 3 benchmark uses deterministic `httpx.MockTransport` fixtures across `saaras:v4` modes (`transcribe`, `codemix`, `translit`) to verify:

- Deterministic 6×6 routing correctness across all 36 native pairs.
- `ScriptValidator` acceptance of code-switched Telugu/Indic + English loanwords.
- `ScriptValidator` rejection of wrong-script leaks with `raw_transcript` & `intermediate_text` preservation.
- Pipeline call counts and header/latency telemetry plumbing.

## Unverified Live Sarvam Assumptions

- Live semantic fidelity, naturalness of `mayura:v1` `output_script="roman"` vs. `fully-native` + `/transliterate`, and `saaras:v4` `codemix` vs. `transcribe` accuracy on real Indian audio remain unverified until an approved live Sarvam evaluation run is executed.
