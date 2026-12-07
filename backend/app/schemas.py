from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: EmailStr
    full_name: str
    daily_goal: int
    reminder_time: str
    timezone: str


class VocabularyIn(BaseModel):
    word: str = Field(min_length=1, max_length=160)
    meaning_vi: str = ""
    definition_en: str = ""
    part_of_speech: str = ""
    cefr_level: str = "B2"
    ipa_uk: str = ""
    ipa_us: str = ""
    example_en: str = ""
    example_vi: str = ""
    source: str = ""


class VocabularyOut(VocabularyIn):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    created_at: datetime


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    color: str = "#54b98a"


class CollectionOut(CollectionIn):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    created_at: datetime


class ReviewIn(BaseModel):
    vocabulary_id: str
    rating: str = Field(pattern="^(Again|Hard|Good|Easy)$")

