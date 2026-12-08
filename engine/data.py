"""Reservations come from a (synthetic) PMS export: data/reservations.csv. Each row carries its lineage."""
from __future__ import annotations
import csv
from datetime import date
from pathlib import Path
from .models import Reservation

ANCHOR = date(2026, 12, 5)
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "reservations.csv"


def make_reservations() -> dict[str, Reservation]:
    out = {}
    with open(CSV_PATH, newline="") as f:
        for n, r in enumerate(csv.DictReader(f), start=2):
            out[r["id"]] = Reservation(
                id=r["id"], tenant_id=r["tenant_id"], property_name=r["property_name"], tier=r["tier"], guest_name=r["guest_name"],
                phone_last4=r["phone_last4"], channel=r["channel"], status=r["status"], check_in=date.fromisoformat(r["check_in"]),
                check_out=date.fromisoformat(r["check_out"]), total_paid=float(r["total_paid"]),
                already_refunded=float(r["already_refunded"]), balance_due=float(r["balance_due"]), code_resends=int(r["code_resends"]),
                unlocks=int(r["unlocks"]), prev_night_vacant=r["prev_night_vacant"] == "True",
                source=f"reservations.csv row {n} ({r['pms']}, synced {r['synced_at']})")
    return out
