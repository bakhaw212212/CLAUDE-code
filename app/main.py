from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Security, status
from fastapi.security.api_key import APIKeyHeader

from app.config import settings
from app.database import init_db
from app.routers import availability, hours, reservations, tables

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str = Security(API_KEY_HEADER)):
    if api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API invalide ou manquante. Fournissez le header X-API-Key.",
        )
    return api_key


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="API Réservation Restaurant",
    description=(
        "API REST pour la gestion des réservations d'un restaurant. "
        "Conçue pour être consommée par un agent vocal IA réceptionniste. "
        "Authentification via header `X-API-Key`."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(
    tables.router,
    prefix="/api/tables",
    tags=["Tables"],
    dependencies=[Security(verify_api_key)],
)
app.include_router(
    hours.router,
    prefix="/api/hours",
    tags=["Horaires"],
    dependencies=[Security(verify_api_key)],
)
app.include_router(
    availability.router,
    prefix="/api/availability",
    tags=["Disponibilité"],
    dependencies=[Security(verify_api_key)],
)
app.include_router(
    reservations.router,
    prefix="/api/reservations",
    tags=["Réservations"],
    dependencies=[Security(verify_api_key)],
)


@app.get("/", tags=["Santé"])
async def root():
    return {"status": "ok", "message": f"API Réservation — {settings.restaurant_name}"}


@app.get("/health", tags=["Santé"])
async def health():
    return {"status": "healthy"}
