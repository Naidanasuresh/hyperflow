# Language Routing Matrix (`LanguageRouter` & `ScriptValidator`)

## Supported Languages (Strict Launch Scope)

| Language | Code | Native Unicode Block | Roman Label |
|---|---|---|---|
| Telugu | `te-IN` | Telugu (`\u0C00–\u0C7F`) | Tenglish |
| Hindi | `hi-IN` | Devanagari (`\u0900–\u097F`) | Hinglish |
| Tamil | `ta-IN` | Tamil (`\u0B80–\u0BFF`) | Tanglish |
| Kannada | `kn-IN` | Kannada (`\u0C80–\u0CFF`) | Kanglish |
| Malayalam | `ml-IN` | Malayalam (`\u0D00–\u0D7F`) | Malayamish |
| English | `en-IN` | Latin (`A–Z`, `a–z`) | English |

## Four Distinct Operations

`apps/api/app/language_engine.py` keeps `source_language`, `target_language`, `target_script`, and `operation` strictly independent:

1. **`identity`**: Same language, same script (`["asr"]`), including `en-IN` → `en-IN` (`roman` or `native`).
2. **`transliterate`**: Same Indic language, `roman` script (`["asr", "transliterate"]`). Cross-language Indic transliteration is rejected (`400 UNSUPPORTED_TRANSLITERATION_PAIR`).
3. **`translate`**: Different language, `native` script (or `en-IN` target) (`["asr", "translate"]` via Mayura `output_script="fully-native"` or `None` for `en-IN`).
4. **`translate_and_transliterate`**: Different Indic language, `roman` script (`["asr", "translate"]` via Mayura `output_script="roman"`).

## Script Validation & Code-Switching Rules

- **Unicode NFC normalization** (`normalize_text_safely`) preserves digits, dates, punctuation, and meaning.
- **Code-switching:** Legitimate English loanwords (Latin characters) inside native Indic output are permitted as long as expected Indic script characters meet `min_indic_ratio` (`0.15`, configurable) and **zero** wrong-Indic-block characters appear.
- **Mismatch Detection:**
  - `SCRIPT_MISMATCH_WRONG_INDIC_BLOCK`: Wrong Indic script block detected (e.g., Devanagari in Tamil output).
  - `SCRIPT_MISMATCH_UNEXPECTED_INDIC`: Indic script leaked into requested `roman` or `en-IN` output.
  - `SCRIPT_MISMATCH_MISSING_NATIVE_SCRIPT`: Native script missing when Indic native output was requested.
- **Failure Preservation:** On `/v1/transcriptions`, any downstream failure or script validation failure preserves `raw_transcript` and `intermediate_text` without silently returning invalid text as successful.
