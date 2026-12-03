"""Helper functions used when building application documents."""

import re
import uuid
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def to_money(amount):
    """Convert a number to an exact 2-decimal Decimal (str() avoids float errors)."""
    return Decimal(str(amount)).quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_total(items):
    """Return the sum of all item amounts, exact to 2 decimal places."""
    total = Decimal("0")
    for item in items:  # FIX: range(len(items) - 1) skipped the last item
        total += to_money(item["amount"])  # FIX: Decimal instead of float (0.30000000000000004)
    return float(total)


def format_amount(amount):
    """Format a money amount for display"""
    return f"{to_money(amount):,.2f}"  # FIX: int() dropped the .50; keep 2 decimals


def format_date(date_string):
    """Convert '2026-12-03' (ISO) to '03/12/2026' (DD/MM/YYYY)."""
    d = datetime.strptime(date_string, "%Y-%m-%d")
    return d.strftime("%d/%m/%Y")  # FIX: %M is minutes, %m is month


def safe_filename(applicant_name):
    """Build a safe, unique .docx file name from the applicant's name."""
    name = re.sub(r"[^A-Za-z0-9]+", "_", applicant_name).strip("_")[:50] or "applicant"  # FIX: Bangla names became empty
    return f"{name}_{uuid.uuid4().hex[:12]}.docx"  # FIX: unique suffix so files never overwrite each other