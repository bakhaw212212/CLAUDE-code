from datetime import date, time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Table
from app.schemas import AvailableTable, AvailableTablesResponse, TableCreate, TableResponse, TableUpdate
from app.services.availability import get_available_tables_for_slot

router = APIRouter()


@router.get("/", response_model=list[TableResponse])
async def list_tables(
    active_only: bool = Query(True, description="Retourner uniquement les tables actives"),
    db: AsyncSession = Depends(get_db),
):
    query = select(Table)
    if active_only:
        query = query.where(Table.is_active == True)
    result = await db.execute(query.order_by(Table.name))
    return result.scalars().all()


@router.post("/", response_model=TableResponse, status_code=status.HTTP_201_CREATED)
async def create_table(payload: TableCreate, db: AsyncSession = Depends(get_db)):
    table = Table(**payload.model_dump())
    db.add(table)
    await db.commit()
    await db.refresh(table)
    return table


@router.get("/available", response_model=AvailableTablesResponse)
async def get_available_tables(
    reservation_date: date = Query(..., description="Date (YYYY-MM-DD)"),
    reservation_time: time = Query(..., description="Heure (HH:MM)"),
    party_size: int = Query(..., ge=1, le=50),
    meal_duration_minutes: int = Query(90, ge=15, le=360),
    db: AsyncSession = Depends(get_db),
):
    tables = await get_available_tables_for_slot(
        db, reservation_date, reservation_time, party_size, meal_duration_minutes
    )
    return AvailableTablesResponse(
        date=reservation_date,
        time=reservation_time,
        party_size=party_size,
        available_tables=[
            AvailableTable(id=t.id, name=t.name, capacity=t.capacity, location=t.location)
            for t in tables
        ],
    )


@router.get("/{table_id}", response_model=TableResponse)
async def get_table(table_id: int, db: AsyncSession = Depends(get_db)):
    table = await db.get(Table, table_id)
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table introuvable.")
    return table


@router.patch("/{table_id}", response_model=TableResponse)
async def update_table(table_id: int, payload: TableUpdate, db: AsyncSession = Depends(get_db)):
    table = await db.get(Table, table_id)
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table introuvable.")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(table, field, value)
    await db.commit()
    await db.refresh(table)
    return table


@router.delete("/{table_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_table(table_id: int, db: AsyncSession = Depends(get_db)):
    table = await db.get(Table, table_id)
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table introuvable.")
    table.is_active = False
    await db.commit()
