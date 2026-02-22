"""Script de données initiales : tables et horaires d'ouverture."""
import asyncio
from datetime import time

from app.database import AsyncSessionLocal, init_db
from app.models import OpeningHours, ServiceType, Table, TableLocation


TABLES = [
    {"name": "Table 1", "capacity": 2, "location": TableLocation.indoor},
    {"name": "Table 2", "capacity": 2, "location": TableLocation.indoor},
    {"name": "Table 3", "capacity": 4, "location": TableLocation.indoor},
    {"name": "Table 4", "capacity": 4, "location": TableLocation.indoor},
    {"name": "Table 5", "capacity": 4, "location": TableLocation.indoor},
    {"name": "Table 6", "capacity": 6, "location": TableLocation.indoor},
    {"name": "Terrasse A", "capacity": 4, "location": TableLocation.outdoor},
    {"name": "Terrasse B", "capacity": 4, "location": TableLocation.outdoor},
    {"name": "Salon privé", "capacity": 10, "location": TableLocation.private},
]

# day_of_week: 0=lundi … 6=dimanche
OPENING_HOURS = [
    # Déjeuner : mardi à dimanche 12h–14h (dernière résa 13h30), repas 90 min
    *[
        {
            "day_of_week": d,
            "service": ServiceType.lunch,
            "open_time": time(12, 0),
            "close_time": time(14, 30),
            "last_booking_time": time(13, 30),
            "meal_duration_minutes": 90,
            "is_closed": False,
        }
        for d in range(1, 7)  # mardi (1) à dimanche (6)
    ],
    # Dîner : mardi à samedi 19h–22h (dernière résa 21h), repas 90 min
    *[
        {
            "day_of_week": d,
            "service": ServiceType.dinner,
            "open_time": time(19, 0),
            "close_time": time(22, 30),
            "last_booking_time": time(21, 0),
            "meal_duration_minutes": 90,
            "is_closed": False,
        }
        for d in range(1, 6)  # mardi (1) à samedi (5)
    ],
    # Fermé le lundi (jour_0) - pas d'entrée = pas d'horaire disponible
]


async def seed():
    await init_db()
    async with AsyncSessionLocal() as db:
        # Tables
        for t in TABLES:
            db.add(Table(**t))
        # Horaires
        for h in OPENING_HOURS:
            db.add(OpeningHours(**h))
        await db.commit()
    print(f"✓ {len(TABLES)} tables créées")
    print(f"✓ {len(OPENING_HOURS)} créneaux horaires créés")
    print("Base de données initialisée avec succès.")


if __name__ == "__main__":
    asyncio.run(seed())
