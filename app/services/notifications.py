import logging
from typing import TYPE_CHECKING

from app.config import settings

if TYPE_CHECKING:
    from app.models import Reservation

logger = logging.getLogger(__name__)


def _format_date(d) -> str:
    DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    MONTHS = [
        "janvier", "février", "mars", "avril", "mai", "juin",
        "juillet", "août", "septembre", "octobre", "novembre", "décembre",
    ]
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year}"


def _format_time(t) -> str:
    return t.strftime("%Hh%M")


# ─── Email ────────────────────────────────────────────────────────────────────

async def _send_email(to: str, subject: str, body: str) -> None:
    if not settings.mail_username or not settings.mail_password:
        logger.info(f"[Email simulé] À: {to} | Sujet: {subject}")
        return

    try:
        from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType

        conf = ConnectionConfig(
            MAIL_USERNAME=settings.mail_username,
            MAIL_PASSWORD=settings.mail_password,
            MAIL_FROM=settings.mail_from,
            MAIL_FROM_NAME=settings.mail_from_name,
            MAIL_PORT=settings.mail_port,
            MAIL_SERVER=settings.mail_server,
            MAIL_STARTTLS=settings.mail_tls,
            MAIL_SSL_TLS=settings.mail_ssl,
            USE_CREDENTIALS=True,
        )
        message = MessageSchema(
            subject=subject,
            recipients=[to],
            body=body,
            subtype=MessageType.plain,
        )
        fm = FastMail(conf)
        await fm.send_message(message)
        logger.info(f"Email envoyé à {to}")
    except Exception as e:
        logger.error(f"Erreur envoi email à {to}: {e}")


# ─── SMS ──────────────────────────────────────────────────────────────────────

def _send_sms(to: str, message: str) -> None:
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        logger.info(f"[SMS simulé] À: {to} | Message: {message}")
        return

    try:
        from twilio.rest import Client

        client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
        client.messages.create(body=message, from_=settings.twilio_phone_number, to=to)
        logger.info(f"SMS envoyé à {to}")
    except Exception as e:
        logger.error(f"Erreur envoi SMS à {to}: {e}")


# ─── Notification triggers ────────────────────────────────────────────────────

async def send_confirmation_notification(reservation: "Reservation") -> None:
    date_str = _format_date(reservation.reservation_date)
    time_str = _format_time(reservation.reservation_time)
    name = reservation.restaurant_name if hasattr(reservation, "restaurant_name") else settings.restaurant_name

    email_body = (
        f"Bonjour {reservation.customer_name},\n\n"
        f"Votre réservation est confirmée !\n\n"
        f"  Référence : {reservation.reference}\n"
        f"  Date      : {date_str}\n"
        f"  Heure     : {time_str}\n"
        f"  Couverts  : {reservation.party_size} personne(s)\n"
        f"  Restaurant: {settings.restaurant_name}\n"
    )
    if reservation.notes:
        email_body += f"  Remarques : {reservation.notes}\n"
    email_body += (
        f"\nPour modifier ou annuler, appelez-nous au {settings.restaurant_phone}.\n\n"
        f"À très bientôt,\n{settings.restaurant_name}"
    )

    sms_body = (
        f"Réservation confirmée – {settings.restaurant_name}\n"
        f"{reservation.party_size} pers. le {date_str} à {time_str}.\n"
        f"Réf: {reservation.reference}"
    )

    if reservation.customer_email:
        await _send_email(
            reservation.customer_email,
            f"Confirmation de réservation – {settings.restaurant_name}",
            email_body,
        )
    _send_sms(reservation.customer_phone, sms_body)


async def send_update_notification(reservation: "Reservation") -> None:
    date_str = _format_date(reservation.reservation_date)
    time_str = _format_time(reservation.reservation_time)

    email_body = (
        f"Bonjour {reservation.customer_name},\n\n"
        f"Votre réservation a été mise à jour.\n\n"
        f"  Référence : {reservation.reference}\n"
        f"  Date      : {date_str}\n"
        f"  Heure     : {time_str}\n"
        f"  Couverts  : {reservation.party_size} personne(s)\n"
    )
    if reservation.notes:
        email_body += f"  Remarques : {reservation.notes}\n"
    email_body += f"\nÀ très bientôt,\n{settings.restaurant_name}"

    sms_body = (
        f"Réservation modifiée – {settings.restaurant_name}\n"
        f"{reservation.party_size} pers. le {date_str} à {time_str}.\n"
        f"Réf: {reservation.reference}"
    )

    if reservation.customer_email:
        await _send_email(
            reservation.customer_email,
            f"Modification de réservation – {settings.restaurant_name}",
            email_body,
        )
    _send_sms(reservation.customer_phone, sms_body)


async def send_cancellation_notification(reservation: "Reservation") -> None:
    date_str = _format_date(reservation.reservation_date)
    time_str = _format_time(reservation.reservation_time)

    email_body = (
        f"Bonjour {reservation.customer_name},\n\n"
        f"Votre réservation a bien été annulée.\n\n"
        f"  Référence : {reservation.reference}\n"
        f"  Date      : {date_str}\n"
        f"  Heure     : {time_str}\n\n"
        f"Nous espérons vous accueillir prochainement.\n\n"
        f"{settings.restaurant_name}"
    )

    if reservation.customer_email:
        await _send_email(
            reservation.customer_email,
            f"Annulation de réservation – {settings.restaurant_name}",
            email_body,
        )


async def send_reminder_notification(reservation: "Reservation") -> None:
    date_str = _format_date(reservation.reservation_date)
    time_str = _format_time(reservation.reservation_time)

    email_body = (
        f"Bonjour {reservation.customer_name},\n\n"
        f"Rappel : vous avez une réservation demain !\n\n"
        f"  Date    : {date_str}\n"
        f"  Heure   : {time_str}\n"
        f"  Couverts: {reservation.party_size} personne(s)\n\n"
        f"En cas d'empêchement, appelez-nous au {settings.restaurant_phone}.\n\n"
        f"À demain,\n{settings.restaurant_name}"
    )

    sms_body = (
        f"Rappel {settings.restaurant_name} : demain {date_str} à {time_str}, "
        f"{reservation.party_size} pers. Réf: {reservation.reference}. "
        f"Annulation: {settings.restaurant_phone}"
    )

    if reservation.customer_email:
        await _send_email(
            reservation.customer_email,
            f"Rappel de votre réservation – {settings.restaurant_name}",
            email_body,
        )
    _send_sms(reservation.customer_phone, sms_body)
