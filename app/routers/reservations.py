from datetime import date
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import OpeningHours, Reservation, ReservationStatus, ServiceType, Table
from app.schemas import ReservationCreate, ReservationResponse, ReservationUpdate
from app.services.availability import add_minutes, find_available_table, get_booked_table_ids
from app.services.notifications import (
    send_cancellation_notification,
    send_confirmation_notification,
    send_update_notification,
)

router = APIRouter()


async def _get_reservation_or_404(db: AsyncSession, reservation_id: int) -> Reservation:
    result = await db.execute(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .options(selectinload(Reservation.table))
    )
    reservation = result.scalars().first()
    if not reservation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Réservation introuvable.")
    return reservation


async def _generate_reference(db: AsyncSession) -> str:
    result = await db.execute(select(Reservation.id).order_by(Reservation.id.desc()).limit(1))
    last_id = result.scalar() or 0
    return f"RES-{last_id + 1:05d}"


async def _get_meal_duration(
    db: AsyncSession, reservation_date: date, reservation_time, service: ServiceType
) -> int:
    day_of_week = reservation_date.weekday()
    result = await db.execute(
        select(OpeningHours).where(
            and_(
                OpeningHours.day_of_week == day_of_week,
                OpeningHours.service == service,
                OpeningHours.is_closed == False,
            )
        )
    )
    oh = result.scalars().first()
    return oh.meal_duration_minutes if oh else 90


@router.get("/", response_model=list[ReservationResponse])
async def list_reservations(
    reservation_date: Optional[date] = Query(None, description="Filtrer par date"),
    status_filter: Optional[ReservationStatus] = Query(None, alias="status", description="Filtrer par statut"),
    customer_phone: Optional[str] = Query(None, description="Rechercher par téléphone"),
    customer_name: Optional[str] = Query(None, description="Rechercher par nom (insensible à la casse)"),
    db: AsyncSession = Depends(get_db),
):
    query = select(Reservation).options(selectinload(Reservation.table))
    if reservation_date:
        query = query.where(Reservation.reservation_date == reservation_date)
    if status_filter:
        query = query.where(Reservation.status == status_filter)
    if customer_phone:
        query = query.where(Reservation.customer_phone == customer_phone)
    if customer_name:
        query = query.where(Reservation.customer_name.ilike(f"%{customer_name}%"))

    query = query.order_by(Reservation.reservation_date, Reservation.reservation_time)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/", response_model=ReservationResponse, status_code=status.HTTP_201_CREATED)
async def create_reservation(
    payload: ReservationCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    meal_duration = await _get_meal_duration(
        db, payload.reservation_date, payload.reservation_time, payload.service
    )
    end_time = add_minutes(payload.reservation_time, meal_duration)

    if payload.table_id:
        table = await db.get(Table, payload.table_id)
        if not table or not table.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Table introuvable ou inactive."
            )
        if table.capacity < payload.party_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"La table {table.name} a une capacité de {table.capacity} couverts.",
            )
        booked_ids = await get_booked_table_ids(
            db, payload.reservation_date, payload.reservation_time, end_time
        )
        if payload.table_id in booked_ids:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La table demandée est déjà réservée pour ce créneau.",
            )
        table_id = payload.table_id
    else:
        table = await find_available_table(
            db, payload.reservation_date, payload.reservation_time, end_time, payload.party_size
        )
        if not table:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Aucune table disponible pour ce créneau et cette taille de groupe.",
            )
        table_id = table.id

    reference = await _generate_reference(db)

    reservation = Reservation(
        reference=reference,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_email=payload.customer_email,
        party_size=payload.party_size,
        table_id=table_id,
        reservation_date=payload.reservation_date,
        reservation_time=payload.reservation_time,
        end_time=end_time,
        service=payload.service,
        status=ReservationStatus.confirmed,
        notes=payload.notes,
    )
    db.add(reservation)
    await db.commit()

    # Re-fetch with relationship loaded
    reservation = await _get_reservation_or_404(db, reservation.id)
    background_tasks.add_task(send_confirmation_notification, reservation)
    return reservation


@router.get("/ref/{reference}", response_model=ReservationResponse)
async def get_reservation_by_reference(reference: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Reservation)
        .where(Reservation.reference == reference)
        .options(selectinload(Reservation.table))
    )
    reservation = result.scalars().first()
    if not reservation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Réservation introuvable.")
    return reservation


@router.get("/{reservation_id}", response_model=ReservationResponse)
async def get_reservation(reservation_id: int, db: AsyncSession = Depends(get_db)):
    return await _get_reservation_or_404(db, reservation_id)


@router.patch("/{reservation_id}", response_model=ReservationResponse)
async def update_reservation(
    reservation_id: int,
    payload: ReservationUpdate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    reservation = await _get_reservation_or_404(db, reservation_id)

    if reservation.status == ReservationStatus.cancelled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Impossible de modifier une réservation annulée.",
        )

    updates = payload.model_dump(exclude_none=True)

    needs_availability_check = any(
        k in updates for k in ("reservation_date", "reservation_time", "party_size", "table_id", "service")
    )

    if needs_availability_check:
        new_date = updates.get("reservation_date", reservation.reservation_date)
        new_time = updates.get("reservation_time", reservation.reservation_time)
        new_party_size = updates.get("party_size", reservation.party_size)
        new_service = updates.get("service", reservation.service)
        new_table_id = updates.get("table_id")

        meal_duration = await _get_meal_duration(db, new_date, new_time, new_service)
        new_end_time = add_minutes(new_time, meal_duration)

        if new_table_id:
            table = await db.get(Table, new_table_id)
            if not table or not table.is_active:
                raise HTTPException(status_code=400, detail="Table introuvable ou inactive.")
            if table.capacity < new_party_size:
                raise HTTPException(
                    status_code=400, detail=f"Capacité insuffisante ({table.capacity} couverts)."
                )
            booked_ids = await get_booked_table_ids(
                db, new_date, new_time, new_end_time, exclude_reservation_id=reservation_id
            )
            if new_table_id in booked_ids:
                raise HTTPException(status_code=409, detail="La table demandée est déjà réservée pour ce créneau.")
            updates["table_id"] = new_table_id
        else:
            table = await find_available_table(
                db, new_date, new_time, new_end_time, new_party_size, exclude_reservation_id=reservation_id
            )
            if not table:
                raise HTTPException(status_code=409, detail="Aucune table disponible pour ce nouveau créneau.")
            updates["table_id"] = table.id

        updates["end_time"] = new_end_time

    was_cancelled = "status" in updates and updates["status"] == ReservationStatus.cancelled
    for field, value in updates.items():
        setattr(reservation, field, value)

    await db.commit()

    # Re-fetch with relationship loaded
    reservation = await _get_reservation_or_404(db, reservation.id)

    if was_cancelled:
        background_tasks.add_task(send_cancellation_notification, reservation)
    else:
        background_tasks.add_task(send_update_notification, reservation)

    return reservation


@router.delete("/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_reservation(
    reservation_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    reservation = await _get_reservation_or_404(db, reservation_id)
    if reservation.status == ReservationStatus.cancelled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Réservation déjà annulée."
        )

    reservation.status = ReservationStatus.cancelled
    await db.commit()

    background_tasks.add_task(send_cancellation_notification, reservation)
