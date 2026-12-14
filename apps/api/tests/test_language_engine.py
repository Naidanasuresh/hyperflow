"""Unit tests for LanguageRouter and ScriptValidator (all 6 languages & 4 operations)."""
from __future__ import annotations

import pytest

from app.errors import ApiError
from app.language_engine import (
    OperationType,
    language_router,
    script_validator,
)
from app.schemas import LanguageCode, OutputScript


def test_speech_routing_four_operations():
    # 1. Identity: same language + native
    p1 = language_router.route_speech(LanguageCode.TE_IN, LanguageCode.TE_IN, OutputScript.NATIVE)
    assert p1.operation == OperationType.IDENTITY
    assert p1.pipeline_steps == ("asr",)

    # 1b. English-to-English Roman remains identity
    p1b = language_router.route_speech(LanguageCode.EN_IN, LanguageCode.EN_IN, OutputScript.ROMAN)
    assert p1b.operation == OperationType.IDENTITY
    assert p1b.pipeline_steps == ("asr",)

    # 2. Transliterate: same Indic language + roman
    p2 = language_router.route_speech(LanguageCode.TE_IN, LanguageCode.TE_IN, OutputScript.ROMAN)
    assert p2.operation == OperationType.TRANSLITERATE
    assert p2.pipeline_steps == ("asr", "transliterate")

    # 3. Translate: different language + native
    p3 = language_router.route_speech(LanguageCode.TE_IN, LanguageCode.KN_IN, OutputScript.NATIVE)
    assert p3.operation == OperationType.TRANSLATE
    assert p3.pipeline_steps == ("asr", "translate")
    assert p3.mayura_output_script == "fully-native"

    # 4. Translate and transliterate: different Indic language + roman
    p4 = language_router.route_speech(LanguageCode.TE_IN, LanguageCode.HI_IN, OutputScript.ROMAN)
    assert p4.operation == OperationType.TRANSLATE_AND_TRANSLITERATE
    assert p4.pipeline_steps == ("asr", "translate")
    assert p4.mayura_output_script == "roman"


def test_transliteration_rejects_cross_language_indic_pair():
    with pytest.raises(ApiError) as exc:
        language_router.route_transliteration(LanguageCode.TE_IN, LanguageCode.HI_IN, OutputScript.ROMAN)
    assert exc.value.code == "UNSUPPORTED_TRANSLITERATION_PAIR"


def test_translation_rejects_same_language_romanization():
    with pytest.raises(ApiError) as exc:
        language_router.route_translation(LanguageCode.TE_IN, LanguageCode.TE_IN, OutputScript.ROMAN)
    assert exc.value.code == "USE_TRANSLITERATION_FOR_SAME_LANGUAGE"


@pytest.mark.parametrize(
    ("lang", "script", "sample"),
    [
        (LanguageCode.TE_IN, OutputScript.NATIVE, "ఈరోజు client call 4:30 PM కి ఉంది."),
        (LanguageCode.HI_IN, OutputScript.NATIVE, "आज 15-08-2026 को project meeting है।"),
        (LanguageCode.TA_IN, OutputScript.NATIVE, "இன்று server deployment 6:00 PM க்கு நடக்கும்."),
        (LanguageCode.KN_IN, OutputScript.NATIVE, "ನಮ್ಮ budget review ಮೀಟಿಂಗ್ 3:15 PM ಗೆ ಇದೆ."),
        (LanguageCode.ML_IN, OutputScript.NATIVE, "പുതിയ release notes ഉടൻ share ചെയ്യൂ."),
        (LanguageCode.EN_IN, OutputScript.NATIVE, "Meeting is at 10:30 AM in Hyderabad."),
        (LanguageCode.TE_IN, OutputScript.ROMAN, "Ee roju client call 4:30 PM ki undi."),
    ],
)
def test_script_validator_accepts_valid_and_codemixed_text(lang, script, sample):
    res = script_validator.validate(sample, language=lang, output_script=script)
    assert res.valid is True, res.error_message


def test_script_validator_detects_old_dwani_tamil_to_hindi_drift_and_wrong_indic():
    # Regression: Tamil requested in native script but Devanagari returned
    res1 = script_validator.validate(
        "नमस्ते आप कैसे हैं",
        language=LanguageCode.TA_IN,
        output_script=OutputScript.NATIVE,
    )
    assert res1.valid is False
    assert res1.error_code == "SCRIPT_MISMATCH_WRONG_INDIC_BLOCK"

    # Regression: Roman output requested but native Indic leaked
    res2 = script_validator.validate(
        "మీటింగ్ రేపు ఉంది",
        language=LanguageCode.TE_IN,
        output_script=OutputScript.ROMAN,
    )
    assert res2.valid is False
    assert res2.error_code == "SCRIPT_MISMATCH_UNEXPECTED_INDIC"
