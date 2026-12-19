"""In-app events written in the caller's transaction."""
from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite

from app.modules.learners.models import Learner
from .models import Notification


def notify(db, event_id, recipient_user_id, kind, entity_id):
    key = f"{recipient_user_id}:{kind}:{event_id}"
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    db.execute(dialect.insert(Notification).values(
        user_id=recipient_user_id, kind=kind, channel="in_app", dedupe_key=key,
        message=f"{kind.replace('_', ' ').capitalize()} · #{entity_id}"
    ).on_conflict_do_nothing(index_elements=["dedupe_key"]))
    return db.scalar(select(Notification.id).where(Notification.dedupe_key == key))


def notify_learner(db, learner_id, event_id, kind, entity_id):
    user_id = db.scalar(select(Learner.user_id).where(
        Learner.id == learner_id, Learner.deleted_at.is_(None)))
    if user_id:
        return notify(db, event_id, user_id, kind, entity_id)
