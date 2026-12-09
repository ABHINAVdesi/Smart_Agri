from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SignUpInput(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_]+$")
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class LoginInput(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=1, max_length=128)


class UserOutput(BaseModel):
    id: int
    username: str
    email: EmailStr
    is_email_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScanOutput(BaseModel):
    id: int
    crop: str
    original_filename: str
    content_type: str
    file_size: int
    status: str
    predicted_label: str | None
    confidence: float | None
    recommendation: str | None
    recommendation_actions: list[str] | None
    prediction_mode: str
    is_confident: bool | None
    explanation: str | None
    created_at: datetime
    image_url: str = ""

    model_config = ConfigDict(from_attributes=True)


class ScanHistoryOutput(BaseModel):
    scans: list[ScanOutput]
    total: int
    limit: int
    offset: int
