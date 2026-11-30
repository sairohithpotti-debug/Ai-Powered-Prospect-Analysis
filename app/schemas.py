from typing import Literal
from pydantic import BaseModel, Field, field_validator

SupportedPlatform = Literal[
    "Google",
    "LinkedIn",
    "X",
    "YouTube",
    "Instagram",
    "WhatsApp",
    "Facebook",
    "Email",
    "Threads",
]


class ProspectRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=300)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Query cannot be empty.")
        return cleaned


class LocationInfo(BaseModel):
    city: str | None = None
    state: str | None = None
    country: str | None = None


class QueryIntent(BaseModel):
    interest: str = ""
    audience: str = ""
    location: LocationInfo = Field(default_factory=LocationInfo)
    target_type: str = "individual"


class SocialLink(BaseModel):
    platform: SupportedPlatform
    link: str


class Prospect(BaseModel):
    name: str
    location: str | None = None
    social_link: list[SocialLink] = Field(default_factory=list)


class ProspectResponse(BaseModel):
    success: bool = True
    query: str
    total_prospects: int
    prospects: list[Prospect]
