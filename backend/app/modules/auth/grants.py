from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe

from sqlalchemy import delete, select

from app.core.errors import require
from .models import AccessGrant, User


def digest(token):
    return sha256(token.encode()).hexdigest()


def revoke(db, subject):
    db.execute(delete(AccessGrant).where(AccessGrant.subject == subject))


def issue(db, subject, key=None):
    revoke(db, subject)
    token = token_urlsafe(32)
    db.add(AccessGrant(subject=subject, digest=digest(token), request_key=key,
                       expires_at=datetime.now(timezone.utc) + timedelta(hours=24)))
    db.flush()
    return token


def resolve(db, token, purpose, consume=False):
    condition = (AccessGrant.digest == digest(token),
                 AccessGrant.subject.startswith(purpose + ":"),
                 AccessGrant.expires_at > datetime.now(timezone.utc))
    stmt = (delete(AccessGrant).returning(AccessGrant.subject) if consume
            else select(AccessGrant.subject))
    subject = db.scalar(stmt.where(*condition))
    require(subject, "NOT_FOUND", "Invalid or expired link", 404)
    return int(subject.split(":")[1])


def provision(db, name, email, role):
    address = email.strip().lower()
    require(len(address) <= 160 and address.count("@") == 1 and all(address.split("@"))
            and not any(c.isspace() for c in address), "INVALID_EMAIL", "Provide a valid email")
    require(not db.scalar(select(User.id).where(User.email == address)),
            "ACCOUNT_EXISTS", "Contact already registered", 409)
    user = User(email=address, full_name=name, role=role, is_active=False, password_hash="!")
    db.add(user)
    db.flush()
    return user
