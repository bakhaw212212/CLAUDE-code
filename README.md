# Système de Réservation Restaurant

API REST complète pour la gestion des réservations d'un restaurant, conçue pour être consommée par un **agent vocal IA réceptionniste** existant.

## Fonctionnalités

- **Réservations** : création, consultation, modification, annulation avec assignation automatique de table
- **Tables** : gestion des tables (capacité, emplacement indoor/outdoor/privé)
- **Horaires** : configuration des services déjeuner/dîner par jour de semaine
- **Disponibilité** : vérification temps réel des créneaux libres
- **Notifications** : email (SMTP) et SMS (Twilio) automatiques

## Stack

- **FastAPI** + **SQLAlchemy async** + **SQLite** (PostgreSQL-ready)
- **Pydantic v2** pour la validation
- **Alembic** pour les migrations

---

## Installation

```bash
# Cloner le dépôt et installer les dépendances
pip install -r requirements.txt

# Copier et configurer les variables d'environnement
cp .env.example .env
# Éditer .env avec vos clés API, SMTP, Twilio...

# Appliquer les migrations
alembic upgrade head

# Charger les données initiales (tables et horaires)
python seed.py

# Démarrer le serveur
uvicorn app.main:app --reload
```

L'API est disponible sur `http://localhost:8000`
La documentation Swagger est sur `http://localhost:8000/docs`

---

## Authentification

Toutes les requêtes nécessitent le header :
```
X-API-Key: <votre-clé-api>
```

Configurez `API_KEY` dans le fichier `.env`.

---

## Endpoints Principaux

### Disponibilité (pour l'agent vocal)

```
GET /api/availability/slots?date=2024-12-20&party_size=4
GET /api/availability/slots?date=2024-12-20&party_size=4&service=dinner
```

Retourne les créneaux disponibles avec le nombre de tables libres.

### Réservations

```
POST   /api/reservations          # Créer
GET    /api/reservations          # Lister (filtres: date, status, customer_phone, customer_name)
GET    /api/reservations/{id}     # Détail
GET    /api/reservations/ref/{ref} # Lookup par référence
PATCH  /api/reservations/{id}     # Modifier
DELETE /api/reservations/{id}     # Annuler
```

### Tables

```
GET    /api/tables                # Lister
POST   /api/tables                # Créer
PATCH  /api/tables/{id}           # Modifier
DELETE /api/tables/{id}           # Désactiver
GET    /api/tables/available      # Tables libres pour date/heure/party_size
```

### Horaires

```
GET    /api/hours                 # Lister
POST   /api/hours                 # Créer
PATCH  /api/hours/{id}            # Modifier
```

---

## Intégration Agent Vocal

L'agent vocal se connecte **uniquement via l'API REST**. Flux typique :

1. **Nouvelle réservation** :
   - `GET /api/availability/slots?date=...&party_size=...` → créneaux libres
   - `POST /api/reservations` → création (table assignée automatiquement)

2. **Modification** :
   - `GET /api/reservations?customer_phone=...` → retrouver la réservation
   - `PATCH /api/reservations/{id}` → mettre à jour

3. **Annulation** :
   - `DELETE /api/reservations/{id}`

4. **Consultation** :
   - `GET /api/reservations?customer_phone=...`
   - `GET /api/reservations/ref/{reference}`

### Exemple de corps pour créer une réservation

```json
{
  "customer_name": "Marie Dupont",
  "customer_phone": "+33612345678",
  "customer_email": "marie@example.com",
  "party_size": 4,
  "reservation_date": "2024-12-20",
  "reservation_time": "19:30",
  "service": "dinner",
  "notes": "Allergie aux noix"
}
```

La réponse inclut le champ `reference` (ex: `RES-00042`) à communiquer au client.

---

## Notifications

Les notifications sont envoyées **automatiquement** :

| Événement | Email | SMS |
|-----------|-------|-----|
| Création | ✅ | ✅ |
| Modification | ✅ | ✅ |
| Annulation | ✅ | ❌ |

Pour activer les rappels J-1, planifiez `send_reminder_notification` via un job cron ou APScheduler.

---

## Variables d'Environnement

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | URL SQLAlchemy (par défaut SQLite) |
| `API_KEY` | Clé d'authentification de l'API |
| `MAIL_*` | Configuration SMTP |
| `TWILIO_*` | Configuration Twilio SMS |
| `RESTAURANT_NAME` | Nom du restaurant (utilisé dans les notifications) |
| `RESTAURANT_PHONE` | Téléphone du restaurant |
