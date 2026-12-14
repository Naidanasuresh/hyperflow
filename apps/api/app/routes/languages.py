"""Supported languages route."""
from __future__ import annotations

from fastapi import APIRouter

from app.schemas import LanguageCode, LanguageInfo, LanguagesResponse, OutputScript

router = APIRouter(prefix="/v1", tags=["languages"])

_LANGUAGES = [
    LanguageInfo(code=LanguageCode.TE_IN, name="Telugu", native_script="Telu", roman_label="Tenglish"),
    LanguageInfo(code=LanguageCode.HI_IN, name="Hindi", native_script="Deva", roman_label="Hinglish"),
    LanguageInfo(code=LanguageCode.TA_IN, name="Tamil", native_script="Taml", roman_label="Tanglish"),
    LanguageInfo(code=LanguageCode.KN_IN, name="Kannada", native_script="Knda", roman_label="Kanglish"),
    LanguageInfo(code=LanguageCode.ML_IN, name="Malayalam", native_script="Mlym", roman_label="Malayamish"),
    LanguageInfo(code=LanguageCode.EN_IN, name="English", native_script="Latn", roman_label="English"),
]


@router.get("/languages", response_model=LanguagesResponse)
async def list_languages() -> LanguagesResponse:
    return LanguagesResponse(
        languages=_LANGUAGES,
        output_scripts=[OutputScript.NATIVE, OutputScript.ROMAN],
    )
