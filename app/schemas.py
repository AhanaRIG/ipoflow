from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
UPI_PATTERN = r"^[A-Za-z0-9.\-_]{2,100}@[A-Za-z]{2,30}$"


class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class InvestorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str


class IPOIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    symbol: str = Field(min_length=1, max_length=20)
    price_min: int = Field(ge=1)
    price_max: int = Field(ge=1)
    lot_size: int = Field(ge=1)
    max_lots: int = Field(ge=1)
    opens_at: datetime
    closes_at: datetime

    @model_validator(mode="after")
    def check_ranges(self):
        if self.price_min > self.price_max:
            raise ValueError("price_min must be <= price_max")
        if self.opens_at >= self.closes_at:
            raise ValueError("opens_at must be before closes_at")
        return self


class IPOOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    symbol: str
    price_min: int
    price_max: int
    lot_size: int
    max_lots: int
    opens_at: datetime
    closes_at: datetime
    is_closed: bool


class ApplicationIn(BaseModel):
    ipo_id: str
    lots: int = Field(ge=1, le=10_000)
    bid_price: int = Field(ge=1)
    upi_id: str = Field(pattern=UPI_PATTERN)


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ipo_id: str
    lots: int
    bid_price: int
    upi_id: str
    amount: int
    status: str
    reject_reason: str | None
    created_at: datetime
    updated_at: datetime


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: str | None
    to_status: str
    reason: str | None
    created_at: datetime


class CallbackIn(BaseModel):
    event_id: str = Field(min_length=1, max_length=64)
    application_id: str = Field(min_length=1, max_length=36)
    status: Literal["APPROVED", "FAILED", "EXPIRED"]
