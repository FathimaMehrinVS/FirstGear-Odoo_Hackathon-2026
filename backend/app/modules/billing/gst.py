from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def as_decimal(value: Decimal | int | float | str) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def money(value: Decimal | int | float | str) -> Decimal:
    return as_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class PriceLine:
    taxable_amount: Decimal
    gst_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    total_amount: Decimal


def price_line(unit_price: Decimal | int | float | str, quantity: int = 1, gst_rate: Decimal | int | float | str = 18) -> PriceLine:
    if quantity <= 0:
        raise ValueError("Quantity must be a positive integer.")
    unit = money(unit_price)
    rate = as_decimal(gst_rate)
    taxable = money(unit * quantity)
    gst = money(taxable * rate / Decimal("100"))
    cgst = money(gst / Decimal("2"))
    sgst = gst - cgst
    return PriceLine(taxable, gst, cgst, sgst, taxable + gst)


def government_fee(value: Decimal | int | float | str) -> PriceLine:
    amount = money(value)
    if amount < 0:
        raise ValueError("Government fee cannot be negative.")
    zero = Decimal("0.00")
    return PriceLine(amount, zero, zero, zero, amount)
