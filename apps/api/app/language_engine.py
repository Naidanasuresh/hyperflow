"""Authoritative 6-language router and Unicode-aware script validator.

Separates `source_language`, `target_language`, `target_script`, and `operation`
across the four canonical operations:
- identity
- transliterate
- translate
- translate_and_transliterate
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import Enum

from app.errors import ApiError
from app.schemas import LanguageCode, OutputScript


class OperationType(str, Enum):
    IDENTITY = "identity"
    TRANSLITERATE = "transliterate"
    TRANSLATE = "translate"
    TRANSLATE_AND_TRANSLITERATE = "translate_and_transliterate"


@dataclass(frozen=True)
class LanguageRoutePlan:
    source_language: LanguageCode
    target_language: LanguageCode
    target_script: OutputScript
    operation: OperationType
    pipeline_steps: tuple[str, ...]
    mayura_output_script: str | None = None
    transliterate_target_code: str | None = None


@dataclass(frozen=True)
class ScriptValidationResult:
    valid: bool
    expected_script: str
    detected_scripts: tuple[str, ...]
    error_code: str | None = None
    error_message: str | None = None


_INDIC_RANGES: dict[LanguageCode, tuple[str, int, int]] = {
    LanguageCode.TE_IN: ("Telu", 0x0C00, 0x0C7F),
    LanguageCode.HI_IN: ("Deva", 0x0900, 0x097F),
    LanguageCode.TA_IN: ("Taml", 0x0B80, 0x0BFF),
    LanguageCode.KN_IN: ("Knda", 0x0C80, 0x0CFF),
    LanguageCode.ML_IN: ("Mlym", 0x0D00, 0x0D7F),
}


def normalize_text_safely(text: str) -> str:
    """Apply Unicode NFC normalization and collapse outer whitespace without altering meaning."""
    return unicodedata.normalize("NFC", text).strip()


class LanguageRouter:
    """Deterministic 6-language router separating language from output script."""

    @staticmethod
    def route_speech(
        source_language: LanguageCode,
        target_language: LanguageCode,
        target_script: OutputScript,
    ) -> LanguageRoutePlan:
        if source_language == target_language:
            if target_script == OutputScript.NATIVE or source_language == LanguageCode.EN_IN:
                return LanguageRoutePlan(
                    source_language=source_language,
                    target_language=target_language,
                    target_script=OutputScript.NATIVE if source_language == LanguageCode.EN_IN else target_script,
                    operation=OperationType.IDENTITY,
                    pipeline_steps=("asr",),
                )
            return LanguageRoutePlan(
                source_language=source_language,
                target_language=target_language,
                target_script=OutputScript.ROMAN,
                operation=OperationType.TRANSLITERATE,
                pipeline_steps=("asr", "transliterate"),
                transliterate_target_code=LanguageCode.EN_IN.value,
            )

        if target_language == LanguageCode.EN_IN or target_script == OutputScript.NATIVE:
            mayura_script = None if target_language == LanguageCode.EN_IN else "fully-native"
            return LanguageRoutePlan(
                source_language=source_language,
                target_language=target_language,
                target_script=OutputScript.NATIVE if target_language == LanguageCode.EN_IN else target_script,
                operation=OperationType.TRANSLATE,
                pipeline_steps=("asr", "translate"),
                mayura_output_script=mayura_script,
            )

        return LanguageRoutePlan(
            source_language=source_language,
            target_language=target_language,
            target_script=OutputScript.ROMAN,
            operation=OperationType.TRANSLATE_AND_TRANSLITERATE,
            pipeline_steps=("asr", "translate"),
            mayura_output_script="roman",
        )

    @staticmethod
    def route_translation(
        source_language: LanguageCode,
        target_language: LanguageCode,
        target_script: OutputScript,
    ) -> LanguageRoutePlan:
        if source_language == target_language:
            if target_script == OutputScript.NATIVE or source_language == LanguageCode.EN_IN:
                return LanguageRoutePlan(
                    source_language=source_language,
                    target_language=target_language,
                    target_script=target_script,
                    operation=OperationType.IDENTITY,
                    pipeline_steps=(),
                )
            raise ApiError(
                400,
                "USE_TRANSLITERATION_FOR_SAME_LANGUAGE",
                "Same-language Romanization must use transliteration, not translation.",
            )

        if target_language == LanguageCode.EN_IN or target_script == OutputScript.NATIVE:
            return LanguageRoutePlan(
                source_language=source_language,
                target_language=target_language,
                target_script=target_script,
                operation=OperationType.TRANSLATE,
                pipeline_steps=("translate",),
                mayura_output_script=None if target_language == LanguageCode.EN_IN else "fully-native",
            )

        return LanguageRoutePlan(
            source_language=source_language,
            target_language=target_language,
            target_script=OutputScript.ROMAN,
            operation=OperationType.TRANSLATE_AND_TRANSLITERATE,
            pipeline_steps=("translate",),
            mayura_output_script="roman",
        )

    @staticmethod
    def route_transliteration(
        source_language: LanguageCode,
        target_language: LanguageCode,
        target_script: OutputScript = OutputScript.ROMAN,
    ) -> LanguageRoutePlan:
        # English-to-English Roman remains identity.
        if source_language == LanguageCode.EN_IN and target_language == LanguageCode.EN_IN:
            return LanguageRoutePlan(
                source_language=source_language,
                target_language=target_language,
                target_script=OutputScript.NATIVE,
                operation=OperationType.IDENTITY,
                pipeline_steps=(),
            )

        # Same-language Romanization can be expressed as (te-IN, te-IN, roman)
        # or via legacy target_language=en-IN for Indic -> Roman.
        if source_language == target_language:
            if target_script == OutputScript.NATIVE:
                return LanguageRoutePlan(
                    source_language=source_language,
                    target_language=target_language,
                    target_script=OutputScript.NATIVE,
                    operation=OperationType.IDENTITY,
                    pipeline_steps=(),
                )
            return LanguageRoutePlan(
                source_language=source_language,
                target_language=source_language,
                target_script=OutputScript.ROMAN,
                operation=OperationType.TRANSLITERATE,
                pipeline_steps=("transliterate",),
                transliterate_target_code=LanguageCode.EN_IN.value,
            )

        if target_language == LanguageCode.EN_IN and source_language != LanguageCode.EN_IN:
            return LanguageRoutePlan(
                source_language=source_language,
                target_language=source_language,
                target_script=OutputScript.ROMAN,
                operation=OperationType.TRANSLITERATE,
                pipeline_steps=("transliterate",),
                transliterate_target_code=LanguageCode.EN_IN.value,
            )

        if source_language == LanguageCode.EN_IN and target_language != LanguageCode.EN_IN:
            return LanguageRoutePlan(
                source_language=source_language,
                target_language=target_language,
                target_script=OutputScript.NATIVE,
                operation=OperationType.TRANSLITERATE,
                pipeline_steps=("transliterate",),
                transliterate_target_code=target_language.value,
            )

        raise ApiError(
            400,
            "UNSUPPORTED_TRANSLITERATION_PAIR",
            "Cross-language Indic conversion requires translation, not transliteration.",
        )


class ScriptValidator:
    """Validates output text script against expected Unicode blocks while allowing code-mixing."""

    def __init__(self, *, min_indic_ratio: float = 0.15) -> None:
        self.min_indic_ratio = min_indic_ratio

    @staticmethod
    def detect_scripts(text: str) -> tuple[dict[str, int], int]:
        counts: dict[str, int] = {}
        alpha_total = 0
        for ch in text:
            if not ch.isalpha():
                continue
            alpha_total += 1
            cp = ord(ch)
            matched = False
            for _lang, (script_name, start, end) in _INDIC_RANGES.items():
                if start <= cp <= end:
                    counts[script_name] = counts.get(script_name, 0) + 1
                    matched = True
                    break
            if not matched and ((0x0041 <= cp <= 0x007A) or (0x00C0 <= cp <= 0x024F)):
                counts["Latn"] = counts.get("Latn", 0) + 1
        return counts, alpha_total

    def validate(
        self,
        text: str,
        *,
        language: LanguageCode,
        output_script: OutputScript,
    ) -> ScriptValidationResult:
        normalized = normalize_text_safely(text)
        if not normalized:
            return ScriptValidationResult(
                valid=False,
                expected_script="Latn" if (output_script == OutputScript.ROMAN or language == LanguageCode.EN_IN) else _INDIC_RANGES[language][0],
                detected_scripts=(),
                error_code="EMPTY_OUTPUT",
                error_message="Output text is empty.",
            )

        counts, alpha_total = self.detect_scripts(normalized)
        detected = tuple(sorted(counts.keys()))

        # Numeric/symbol-only strings (e.g., "100", "4:30") are script-neutral.
        if alpha_total == 0:
            expected = (
                "Latn"
                if (output_script == OutputScript.ROMAN or language == LanguageCode.EN_IN)
                else _INDIC_RANGES[language][0]
            )
            return ScriptValidationResult(valid=True, expected_script=expected, detected_scripts=detected)

        if output_script == OutputScript.ROMAN or language == LanguageCode.EN_IN:
            unexpected_indic = [s for s in counts if s != "Latn"]
            if unexpected_indic:
                return ScriptValidationResult(
                    valid=False,
                    expected_script="Latn",
                    detected_scripts=detected,
                    error_code="SCRIPT_MISMATCH_UNEXPECTED_INDIC",
                    error_message=f"Expected Latin/Roman script but detected {', '.join(unexpected_indic)}.",
                )
            if counts.get("Latn", 0) == 0:
                return ScriptValidationResult(
                    valid=False,
                    expected_script="Latn",
                    detected_scripts=detected,
                    error_code="SCRIPT_MISMATCH_NO_LATIN",
                    error_message="Expected Latin/Roman characters in output.",
                )
            return ScriptValidationResult(valid=True, expected_script="Latn", detected_scripts=detected)

        expected_script = _INDIC_RANGES[language][0]
        wrong_indic = [s for s in counts if s not in {expected_script, "Latn"}]
        if wrong_indic:
            return ScriptValidationResult(
                valid=False,
                expected_script=expected_script,
                detected_scripts=detected,
                error_code="SCRIPT_MISMATCH_WRONG_INDIC_BLOCK",
                error_message=f"Expected {expected_script} script for {language.value} but detected {', '.join(wrong_indic)}.",
            )

        indic_count = counts.get(expected_script, 0)
        if indic_count == 0 or (indic_count / alpha_total) < self.min_indic_ratio:
            return ScriptValidationResult(
                valid=False,
                expected_script=expected_script,
                detected_scripts=detected,
                error_code="SCRIPT_MISMATCH_MISSING_NATIVE_SCRIPT",
                error_message=f"Expected {expected_script} script for {language.value}, got {', '.join(detected) or 'none'}.",
            )

        return ScriptValidationResult(valid=True, expected_script=expected_script, detected_scripts=detected)


language_router = LanguageRouter()
script_validator = ScriptValidator()
