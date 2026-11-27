"""HTTP request models for the v1 API."""
from pydantic import BaseModel, ConfigDict, Field


class UnderstandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str
    pack: str = "ur-roman-en"
    domain: str = "banking"
    region: str | None = Field(default=None, max_length=64)
    explain: bool = False
