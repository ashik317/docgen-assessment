import re
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Item(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)  # reject NaN / Infinity

    description: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0, le=1_000_000_000, description="Must be greater than 0")

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description must not be empty")
        return v.strip()


class ApplicationRequest(BaseModel):
    applicant_name: str = Field(min_length=1, max_length=200)
    address: Optional[str] = Field(default=None, max_length=500)
    application_date: str = Field(description="YYYY-MM-DD, not in the future")
    is_priority: bool = False
    remarks: Optional[str] = Field(default=None, max_length=2000)
    reference_number: Optional[str] = Field(default=None, max_length=100)
    currency: Optional[str] = Field(default="BDT", description="3-letter code, e.g. BDT, USD")
    items: List[Item] = Field(min_length=1, description="At least one fee item")

    @field_validator("currency")
    @classmethod
    def valid_currency(cls, v: Optional[str]) -> str:
        if v is None:  # explicit null -> same as not sent
            return "BDT"
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", v):
            raise ValueError("currency must be a 3-letter code such as BDT or USD")
        return v

    @field_validator("applicant_name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("applicant_name must not be empty")
        return v.strip()

    @field_validator("application_date")
    @classmethod
    def valid_past_date(cls, v: str) -> str:
        if not _ISO_DATE.match(v):  # strptime alone would also accept '2026-2-3'
            raise ValueError("application_date must be in YYYY-MM-DD format")
        try:
            parsed = datetime.strptime(v, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError(f"application_date '{v}' is not a real calendar date")
        if parsed > date.today():
            raise ValueError("application_date cannot be in the future")
        return v