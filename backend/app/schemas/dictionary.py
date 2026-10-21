from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

class DictionaryWordBase(BaseModel):
    word: str
    ipa: Optional[str] = None
    part_of_speech: Optional[str] = None
    meaning_vi: str
    definition_en: Optional[str] = None
    example_sentence: Optional[str] = None
    example_translation: Optional[str] = None
    audio_url: Optional[str] = None
    level: Optional[str] = "A1"

class DictionaryWordCreate(DictionaryWordBase):
    pass

class DictionaryWordResponse(DictionaryWordBase):
    id: int
    created_at: Optional[datetime] = None
    suggested_correction: Optional[str] = None
    original_query: Optional[str] = None

    class Config:
        from_attributes = True

class SearchHistoryResponse(BaseModel):
    id: int
    user_id: int
    word: DictionaryWordResponse
    searched_at: Optional[datetime] = None

    class Config:
        from_attributes = True

