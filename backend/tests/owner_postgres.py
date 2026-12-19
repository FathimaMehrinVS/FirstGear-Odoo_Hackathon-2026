"""Manual check on a seeded, disposable PostgreSQL cluster only. Adds test payment data."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from os import getenv
from secrets import token_hex
from threading import Barrier

from sqlalchemy import select

from app.core.db import engine, SessionLocal
from app.core.errors import AppError
from app.main import app
from app.modules.billing.models import Invoice, Payment
from app.modules.billing.schemas import PaymentCreate
from app.modules.billing.service import record_payment


def run():
    if (getenv("APP_ENV") != "test" or engine.url.host != "127.0.0.1"
            or engine.url.database != "firstgear_test" or engine.url.port != 55483
            or engine.url.query or engine.dialect.name != "postgresql"):
        raise RuntimeError("Requires isolated firstgear_test on port 55483")
    with SessionLocal() as db:
        ids = db.scalars(select(Invoice.id).where(Invoice.status != "void",
            Invoice.total_amount - Invoice.amount_paid >= 1).order_by(Invoice.id).limit(2)).all()
        assert len(ids) == 2, "Seed two payable invoices first"
    for pair in (ids, [ids[0], ids[0]]):
        barrier = Barrier(2)
        key = token_hex(16)

        def submit(invoice):
            with SessionLocal() as db:
                barrier.wait(timeout=10)
                try:
                    receipt = record_payment(db, invoice, PaymentCreate(amount=Decimal("0.01"),
                                             method="cash"), key)
                    return receipt["payment_id"]
                except AppError as exc:
                    assert exc.code == "IDEMPOTENCY_CONFLICT"
                    return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(submit, pair))
        with SessionLocal() as db:
            payment = db.scalars(select(Payment).where(Payment.idempotency_key == key)).one()
            assert outcomes.count(payment.id) == (2 if pair[0] == pair[1] else 1)
            assert payment.amount == Decimal("0.01")
    print("Payment replay and cross-invoice races passed")


if __name__ == "__main__":
    run()
