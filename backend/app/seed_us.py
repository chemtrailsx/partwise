"""US sample dataset: a fictional Dallas-Fort Worth dealer group (illustrative data only).

Store positions are chosen so the showcase scenarios behave like the India dataset
(same-day sister store, next-day store, one store beyond the transfer radius).
Prices are USD; used-part prices keep the same ratio to new as the India dataset.
"""
from datetime import date, timedelta

from . import seed as india

TODAY = date.today()


def _d(years: float) -> str:
    return (TODAY + timedelta(days=int(365 * years))).isoformat()


ROOFTOPS = [
    ("KOR", "Summit Auto Plano", "Plano", "Collin County", 33.0198, -96.6989, 1),
    ("IND", "Summit Auto Richardson", "Richardson", "Dallas County", 32.9483, -96.7299, 0),
    ("ECY", "Summit Auto Garland", "Garland", "Dallas County", 32.9126, -96.6389, 0),
    ("WFD", "Summit Auto Frisco", "Frisco", "Collin County", 33.1507, -96.8236, 0),
    ("YLK", "Summit Auto McKinney", "McKinney", "Collin County", 33.1972, -96.6398, 0),
    ("HSK", "Summit Auto Denton", "Denton", "Denton County", 33.2148, -97.1331, 0),
]

USD_NEW = {
    "ALT-2290": 420, "STM-1180": 350, "ACC-5510": 950, "RAD-7020": 380, "WPM-3310": 180, "TRB-9900": 1900,
    "INJ-4410": 140, "GBX-6000": 3200, "ECU-8100": 1400, "INF-2500": 1600, "CLU-1500": 750, "PWM-0340": 160,
    "WPR-0260": 140, "HLA-9500": 520, "MIR-4200": 260, "BMP-7800": 450, "DRP-1450": 800, "BRK-PAD-F": 120,
    "BRK-DSC-F": 160, "STR-2400": 1100, "ABG-2100": 900, "SHK-4800": 220,
}
INR_NEW = {p[0]: p[4] for p in india.PARTS}


def usd(part_id: str, inr_price: int) -> int:
    """Same share of the new price as in the India data, rounded to $5."""
    return max(5, int(round(inr_price * USD_NEW[part_id] / INR_NEW[part_id] / 5.0)) * 5)


PARTS = [(pid, name, cat, safety, USD_NEW[pid], co2, lh) for pid, name, cat, safety, _p, co2, lh in india.PARTS]

CUSTOMERS = [
    ("C1", "Ryan Miller", "+1 214 555 0141", 260),
    ("C2", "Priya Shah", "+1 469 555 0172", 90),
    ("C3", "Marcus Johnson", "+1 972 555 0188", 470),
    ("C4", "Emily Chen", "+1 214 555 0123", 0),
    ("C5", "Carlos Rivera", "+1 469 555 0156", 140),
    ("C6", "Ashley Brooks", "+1 972 555 0199", 30),
]

VEHICLES = [
    ("V1", "C1", "Hyundai Elantra GT", "hatchback", 2017, 92000, "KMHH35LE5HU012034", "2020-03-31", 1, ["hvac", "engine"], _d(0.6)),
    ("V2", "C2", "Honda Civic", "sedan", 2015, 128000, "19XFB2F59FE201187", "2018-06-30", 0, [], None),
    ("V3", "C3", "Ford Mustang Mach-E", "SUV", 2025, 9000, "3FMTK3SU5SMA00412", _d(2.4), 0, [], None),
    ("V4", "C4", "Ford F-250 Super Duty", "truck", 2012, 210000, "1FT7W2BT0CEA30881", "2015-01-31", 0, [], None),
    ("V5", "C5", "Toyota Corolla", "sedan", 2019, 64000, "5YFBURHE0KP312276", "2022-05-31", 1, ["engine", "transmission"], _d(0.9)),
    ("V6", "C6", "Jeep Wrangler", "SUV", 2016, 141000, "1C4BJWDG5GL090551", "2019-09-30", 0, [], None),
]

REPAIR_ORDERS = india.REPAIR_ORDERS
FIXED_STOCK = [(r, p, cond, g, q, usd(p, price), w, d, src) for r, p, cond, g, q, price, w, d, src in india.FIXED_STOCK]
HERO_PARTS = india.HERO_PARTS

SUPPLIERS = [
    ("SUP-RGN", "ReGen Reman Hub", "supplier", "Garland, TX", 32.9000, -96.6200, 1, 4.6, 149),
    ("SUP-GCY", "GreenCycle Auto Recyclers", "supplier", "Mesquite, TX", 32.7668, -96.5992, 2, 4.2, 99),
    ("OEM-EXC", "Carmaker Genuine Exchange", "oem", "Fort Worth, TX", 32.7555, -97.3308, 2, 4.8, 299),
    ("SUP-QKP", "QuickParts Salvage", "supplier", "Sherman, TX", 33.6357, -96.6089, 3, 3.6, 59),
]
LISTINGS = [(s, p, cond, g, usd(p, price), w, q) for s, p, cond, g, price, w, q in india.LISTINGS]
MAKES = ["Toyota", "Ford", "Honda", "Chevrolet", "Nissan", "Hyundai", "Jeep"]

RECALLS = [
    ("RC-25V-014", "Honda Civic", 2014, 2016, "STM-1180", "Starter motor solenoid may fail to engage",
     "Free replacement with the updated OEM starter motor"),
    ("RC-26V-002", "Toyota Corolla", 2019, 2020, "PWM-0340", "Power window motor may overheat",
     "Free replacement with a revised OEM motor"),
    ("RC-26V-009", "Hyundai Elantra", 2016, 2018, "WPR-0260", "Wiper motor may stop in heavy rain",
     "Free replacement with an updated OEM wiper motor"),
]
