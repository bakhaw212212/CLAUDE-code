from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import ServiceType
from app.schemas import AvailabilityResponse, AvailableSlot
from app.services.availability import get_availability_slots

router = APIRouter()


@router.get(
    "/slots",
    response_model=AvailabilityResponse,
    summary="Créneaux disponibles",
    description=(
        "Retourne tous les créneaux horaires disponibles pour une date et un nombre de personnes donnés. "
        "**Endpoint principal pour l'agent vocal.**"
    ),
)
async def available_slots(
    reservation_date: date = Query(..., alias="date", description="Date au format YYYY-MM-DD"),
    party_size: int = Query(..., ge=1, le=50, description="Nombre de personnes"),
    service: Optional[ServiceType] = Query(None, description="Filtrer par service: lunch ou dinner"),
    db: AsyncSession = Depends(get_db),
):
    slots_data = await get_availability_slots(db, reservation_date, party_size, service)
    slots = [
        AvailableSlot(
            time=s["time"],
            service=s["service"],
            available_tables_count=s["available_tables_count"],
            table_ids=s["table_ids"],
        )
        for s in slots_data
    ]
    return AvailabilityResponse(date=reservation_date, party_size=party_size, slots=slots)
