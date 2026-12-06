"""Synthetic reservations. All people/amounts are fake. Dates are relative to ANCHOR."""
from __future__ import annotations
from datetime import date, timedelta
from .models import Reservation

ANCHOR = date(2026, 12, 5)


def _d(n: int) -> date:
    return ANCHOR + timedelta(days=n)


def make_reservations() -> dict[str, Reservation]:
    R = Reservation
    rows = [
        # ---- Palm Cottage (16 units) ----
        R("P-101", "palm", "Seaview Cottage 3", "standard", "Maya Patel", "1111", "direct", "confirmed", _d(10), _d(14), 1200),
        R("P-102", "palm", "Dune Bungalow 1", "standard", "Luis Ortega", "2222", "direct", "confirmed", _d(5), _d(8), 540),
        R("P-103", "palm", "Palm Loft 7", "standard", "Jenna Cole", "3333", "direct", "checked_in", _d(-1), _d(3), 960),
        R("P-104", "palm", "Harbor Studio 2", "standard", "Sam Wright", "4444", "airbnb", "confirmed", _d(20), _d(23), 1500),
        R("P-105", "palm", "Reef House 5", "standard", "Tom Becker", "5555", "direct", "confirmed", _d(1), _d(3), 400),
        R("P-106", "palm", "Coral Cabin 4", "standard", "Ava Chen", "6666", "direct", "confirmed", _d(1), _d(4), 600, prev_night_vacant=False),
        R("P-107", "palm", "Lagoon Loft 6", "standard", "Noah Kim", "7777", "direct", "checked_in", _d(-1), _d(2), 500, balance_due=150),
        # ---- Summit Coast (500 units) ----
        R("S-201", "summit", "Cliffside Villa 12", "luxury", "Priya Nair", "4821", "direct", "confirmed", _d(20), _d(25), 4800),
        R("S-202", "summit", "Marina Condo 204", "standard", "Carlos Mendes", "5532", "direct", "confirmed", _d(9), _d(12), 690),
        R("S-203", "summit", "Bay Studio 18", "standard", "Hannah Fox", "9012", "direct", "confirmed", _d(30), _d(32), 200),
        R("S-204", "summit", "Pier Loft 9", "standard", "David Osei", "3344", "vrbo", "confirmed", _d(12), _d(15), 900),
        R("S-205", "summit", "Summit Lodge 3", "luxury", "Elena Rossi", "4821", "direct", "checked_in", _d(-2), _d(3), 3200),
        R("S-206", "summit", "Harbor Flat 31", "standard", "Mark Liu", "7730", "direct", "confirmed", _d(1), _d(4), 780),
        R("S-207", "summit", "Garden Suite 5", "standard", "Grace Adeyemi", "1190", "direct", "checked_in", _d(-1), _d(2), 640, code_resends=2),
        R("S-208", "summit", "Dock House 44", "standard", "Owen Park", "6068", "direct", "confirmed", _d(1), _d(3), 520, prev_night_vacant=False),
    ]
    return {r.id: r for r in rows}
