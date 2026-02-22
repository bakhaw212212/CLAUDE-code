from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OpeningHours, Reservation, ReservationStatus, ServiceType, Table


def add_minutes(t: time, minutes: int) -> time:
    dt = datetime.combine(date.today(), t) + timedelta(minutes=minutes)
    return dt.time()


def times_overlap(start1: time, end1: time, start2: time, end2: time) -> bool:
    return start1 < end2 and start2 < end1


async def get_booked_table_ids(
    db: AsyncSession,
    reservation_date: date,
    start_time: time,
    end_time: time,
    exclude_reservation_id: int | None = None,
) -> set[int]:
    query = select(Reservation.table_id).where(
        and_(
            Reservation.reservation_date == reservation_date,
            Reservation.status.notin_([ReservationStatus.cancelled]),
            Reservation.reservation_time < end_time,
            Reservation.end_time > start_time,
        )
    )
    if exclude_reservation_id:
        query = query.where(Reservation.id != exclude_reservation_id)

    result = await db.execute(query)
    return set(result.scalars().all())


async def find_available_table(
    db: AsyncSession,
    reservation_date: date,
    start_time: time,
    end_time: time,
    party_size: int,
    exclude_reservation_id: int | None = None,
) -> Table | None:
    booked_ids = await get_booked_table_ids(db, reservation_date, start_time, end_time, exclude_reservation_id)

    result = await db.execute(
        select(Table).where(
            and_(
                Table.is_active == True,
                Table.capacity >= party_size,
                Table.id.notin_(booked_ids) if booked_ids else True,
            )
        ).order_by(Table.capacity)
    )
    return result.scalars().first()


async def get_availability_slots(
    db: AsyncSession,
    reservation_date: date,
    party_size: int,
    service: ServiceType | None = None,
) -> list[dict]:
    day_of_week = reservation_date.weekday()  # 0=Monday

    hours_query = select(OpeningHours).where(
        and_(
            OpeningHours.day_of_week == day_of_week,
            OpeningHours.is_closed == False,
        )
    )
    if service:
        hours_query = hours_query.where(OpeningHours.service == service)

    result = await db.execute(hours_query)
    opening_hours_list = result.scalars().all()

    slots: list[dict] = []

    for oh in opening_hours_list:
        current_time = oh.open_time
        while current_time <= oh.last_booking_time:
            end_time = add_minutes(current_time, oh.meal_duration_minutes)

            booked_ids = await get_booked_table_ids(db, reservation_date, current_time, end_time)

            available_tables_result = await db.execute(
                select(Table).where(
                    and_(
                        Table.is_active == True,
                        Table.capacity >= party_size,
                        Table.id.notin_(booked_ids) if booked_ids else True,
                    )
                )
            )
            available_tables = available_tables_result.scalars().all()

            if available_tables:
                slots.append(
                    {
                        "time": current_time,
                        "service": oh.service,
                        "available_tables_count": len(available_tables),
                        "table_ids": [t.id for t in available_tables],
                    }
                )

            current_time = add_minutes(current_time, 30)

    return slots


async def get_available_tables_for_slot(
    db: AsyncSession,
    reservation_date: date,
    slot_time: time,
    party_size: int,
    meal_duration_minutes: int = 90,
    exclude_reservation_id: int | None = None,
) -> list[Table]:
    end_time = add_minutes(slot_time, meal_duration_minutes)
    booked_ids = await get_booked_table_ids(db, reservation_date, slot_time, end_time, exclude_reservation_id)

    result = await db.execute(
        select(Table).where(
            and_(
                Table.is_active == True,
                Table.capacity >= party_size,
                Table.id.notin_(booked_ids) if booked_ids else True,
            )
        ).order_by(Table.capacity)
    )
    return result.scalars().all()
