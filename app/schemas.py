from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models import ReservationStatus, ServiceType, TableLocation


# ─── Table schemas ───────────────────────────────────────────────────────────

class TableBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["Table 1"])
    capacity: int = Field(..., ge=1, le=50)
    location: TableLocation = TableLocation.indoor
    is_active: bool = True


class TableCreate(TableBase):
    pass


class TableUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    capacity: Optional[int] = Field(None, ge=1, le=50)
    location: Optional[TableLocation] = None
    is_active: Optional[bool] = None


class TableResponse(TableBase):
    id: int

    model_config = {"from_attributes": True}


# ─── Opening hours schemas ────────────────────────────────────────────────────

class OpeningHoursBase(BaseModel):
    day_of_week: int = Field(..., ge=0, le=6, description="0=Monday, 6=Sunday")
    service: ServiceType
    open_time: time
    close_time: time
    last_booking_time: time
    meal_duration_minutes: int = Field(90, ge=15, le=360)
    is_closed: bool = False


class OpeningHoursCreate(OpeningHoursBase):
    pass


class OpeningHoursUpdate(BaseModel):
    open_time: Optional[time] = None
    close_time: Optional[time] = None
    last_booking_time: Optional[time] = None
    meal_duration_minutes: Optional[int] = Field(None, ge=15, le=360)
    is_closed: Optional[bool] = None


class OpeningHoursResponse(OpeningHoursBase):
    id: int

    model_config = {"from_attributes": True}


# ─── Reservation schemas ──────────────────────────────────────────────────────

class ReservationCreate(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=200)
    customer_phone: str = Field(..., min_length=5, max_length=30)
    customer_email: Optional[EmailStr] = None
    party_size: int = Field(..., ge=1, le=50)
    reservation_date: date
    reservation_time: time
    service: ServiceType
    table_id: Optional[int] = Field(None, description="Assignation manuelle. Si absent, table attribuée automatiquement.")
    notes: Optional[str] = None

    @field_validator("reservation_date")
    @classmethod
    def date_not_in_past(cls, v: date) -> date:
        from datetime import date as dt_date
        if v < dt_date.today():
            raise ValueError("La date de réservation ne peut pas être dans le passé.")
        return v


class ReservationUpdate(BaseModel):
    customer_name: Optional[str] = Field(None, min_length=1, max_length=200)
    customer_phone: Optional[str] = Field(None, min_length=5, max_length=30)
    customer_email: Optional[EmailStr] = None
    party_size: Optional[int] = Field(None, ge=1, le=50)
    reservation_date: Optional[date] = None
    reservation_time: Optional[time] = None
    service: Optional[ServiceType] = None
    table_id: Optional[int] = None
    status: Optional[ReservationStatus] = None
    notes: Optional[str] = None


class ReservationResponse(BaseModel):
    id: int
    reference: str
    customer_name: str
    customer_phone: str
    customer_email: Optional[str]
    party_size: int
    table_id: int
    reservation_date: date
    reservation_time: time
    end_time: time
    service: ServiceType
    status: ReservationStatus
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    table: Optional[TableResponse] = None

    model_config = {"from_attributes": True}


# ─── Availability schemas ─────────────────────────────────────────────────────

class AvailableSlot(BaseModel):
    time: time
    service: ServiceType
    available_tables_count: int
    table_ids: list[int]


class AvailabilityResponse(BaseModel):
    date: date
    party_size: int
    slots: list[AvailableSlot]


class AvailableTable(BaseModel):
    id: int
    name: str
    capacity: int
    location: TableLocation


class AvailableTablesResponse(BaseModel):
    date: date
    time: time
    party_size: int
    available_tables: list[AvailableTable]
