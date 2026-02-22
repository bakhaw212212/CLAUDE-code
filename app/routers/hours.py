from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import OpeningHours
from app.schemas import OpeningHoursCreate, OpeningHoursResponse, OpeningHoursUpdate

router = APIRouter()


@router.get("/", response_model=list[OpeningHoursResponse])
async def list_opening_hours(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(OpeningHours).order_by(OpeningHours.day_of_week, OpeningHours.service)
    )
    return result.scalars().all()


@router.post("/", response_model=OpeningHoursResponse, status_code=status.HTTP_201_CREATED)
async def create_opening_hours(payload: OpeningHoursCreate, db: AsyncSession = Depends(get_db)):
    oh = OpeningHours(**payload.model_dump())
    db.add(oh)
    await db.commit()
    await db.refresh(oh)
    return oh


@router.get("/{hours_id}", response_model=OpeningHoursResponse)
async def get_opening_hours(hours_id: int, db: AsyncSession = Depends(get_db)):
    oh = await db.get(OpeningHours, hours_id)
    if not oh:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Horaire introuvable.")
    return oh


@router.patch("/{hours_id}", response_model=OpeningHoursResponse)
async def update_opening_hours(
    hours_id: int, payload: OpeningHoursUpdate, db: AsyncSession = Depends(get_db)
):
    oh = await db.get(OpeningHours, hours_id)
    if not oh:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Horaire introuvable.")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(oh, field, value)
    await db.commit()
    await db.refresh(oh)
    return oh


@router.delete("/{hours_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_opening_hours(hours_id: int, db: AsyncSession = Depends(get_db)):
    oh = await db.get(OpeningHours, hours_id)
    if not oh:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Horaire introuvable.")
    await db.delete(oh)
    await db.commit()
