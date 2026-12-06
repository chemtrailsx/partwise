"""YAML rules: schema (Pydantic), loading and versioning."""
from __future__ import annotations

import os
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

DEFAULT_RULES_PATH = os.path.join(os.path.dirname(__file__), "..", "rules", "default.yaml")

GRADE_ORDER = {"A": 3, "B": 2, "C": 1}


class Weights(BaseModel):
    price: float = Field(ge=0, le=1)
    wait: float = Field(ge=0, le=1)
    co2: float = Field(ge=0, le=1)
    warranty: float = Field(ge=0, le=1)
    car_age_fit: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _not_all_zero(self):
        if self.price + self.wait + self.co2 + self.warranty + self.car_age_fit <= 0:
            raise ValueError("at least one scoring weight must be above 0")
        return self

    def normalized(self) -> dict[str, float]:
        raw = self.model_dump()
        total = sum(raw.values())
        return {k: v / total for k, v in raw.items()}


class Safety(BaseModel):
    new_only_categories: list[str]


class Warranty(BaseModel):
    factory_excluded_categories: list[str] = ["body"]


class Recycled(BaseModel):
    allowed_conditions: list[Literal["remanufactured", "recycled"]]
    min_grade: Literal["A", "B", "C"]
    max_transfer_km: float = Field(gt=0)
    min_warranty_months: int = Field(ge=0)
    require_cheaper: bool = True
    require_greener: bool = True
    young_car_years: float = Field(ge=0)


class Scoring(BaseModel):
    weights: Weights


class Co2(BaseModel):
    remanufactured_factor: float = Field(gt=0, le=1)
    recycled_factor: float = Field(gt=0, le=1)
    # Uncertainty band for the factors above (low, high): reported as a range, never a single "exact" number.
    remanufactured_range: list[float] = [0.18, 0.78]
    recycled_range: list[float] = [0.03, 0.15]
    transport_kg_per_km: float = Field(ge=0)
    oem_logistics_kg: float = Field(ge=0)
    # Part-specific remanufactured/new ratios where a published LCA exists (part id -> factor).
    remanufactured_by_part: dict[str, float] = {}

    def reman_factor(self, part_id: str | None) -> float:
        return self.remanufactured_by_part.get(part_id or "", self.remanufactured_factor)

    def factor(self, condition: str, part_id: str | None) -> float:
        if condition == "remanufactured":
            return self.reman_factor(part_id)
        if condition == "recycled":
            return self.recycled_factor
        return 1.0


class Logistics(BaseModel):
    same_day_km: float = Field(ge=0)
    oem_order_days: int = Field(ge=0)
    transfer_fee_inr: int = Field(ge=0)


class GreenPoints(BaseModel):
    per_kg_co2: float = Field(ge=0)
    reward_threshold: int = Field(gt=0)
    reward_name: str


class Marketplace(BaseModel):
    include_suppliers: bool = True      # independent remanufacturers / dismantlers
    include_oem_exchange: bool = True   # carmakers' own exchange programmes
    min_supplier_rating: float = Field(default=4.0, ge=0, le=5)


class Workflow(BaseModel):
    require_technician_check: bool = True


class Region(BaseModel):
    code: str = "IN"
    name: str = "India"
    dealer_group: str = "Apex Motors Group"
    currency: str = "INR"
    symbol: str = "₹"
    locale: str = "en-IN"
    tax_label: str = "GST"
    distance_unit: Literal["km", "mi"] = "km"
    languages: list[str] = ["en", "hi", "kn"]
    reporting: str = "SEBI BRSR (Principle 6: Environment)"
    subscription_per_rooftop_month: int = 15000
    phone_prefix: str = "+91"
    example_car: str = "Hyundai i20"


class Supply(BaseModel):
    """Remanufactured-first: extra score points (0-100 scale) by where a used part comes from."""
    oem_reman_bonus: float = Field(default=6, ge=0, le=30)   # carmaker exchange / reman programme
    reman_bonus: float = Field(default=3, ge=0, le=30)       # other remanufacturers


class OemPolicy(BaseModel):
    """Carmaker relationships: for these makes only carmaker-remanufactured parts may replace new."""
    genuine_only_makes: list[str] = []


class Dealer(BaseModel):
    """Gross margin the dealer keeps on the part price, by where the part comes from (assumptions)."""
    new_part_margin: float = Field(default=0.22, ge=0, le=1)
    store_used_margin: float = Field(default=0.45, ge=0, le=1)     # salvage / exchange stock bought cheaply
    supplier_margin: float = Field(default=0.18, ge=0, le=1)
    oem_exchange_margin: float = Field(default=0.25, ge=0, le=1)


class Billing(BaseModel):
    labour_rate_inr_per_hour: int = Field(default=950, ge=0)
    gst_parts_pct: float = Field(default=18, ge=0, le=50)
    gst_labour_pct: float = Field(default=18, ge=0, le=50)


class RuleSet(BaseModel):
    version: int = 1
    scope: str
    note: str = ""
    safety: Safety
    warranty: Warranty
    recycled: Recycled
    scoring: Scoring
    co2: Co2
    logistics: Logistics
    green_points: GreenPoints
    marketplace: Marketplace = Marketplace()
    workflow: Workflow = Workflow()
    dealer: Dealer = Dealer()
    billing: Billing = Billing()
    region: Region = Region()
    supply: Supply = Supply()
    oem_policy: OemPolicy = OemPolicy()


def parse_rules(text: str) -> RuleSet:
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError("rules must be a YAML mapping")
    return RuleSet.model_validate(data)


def default_rules_text(region: str = "IN") -> str:
    path = DEFAULT_RULES_PATH if region == "IN" else os.path.join(os.path.dirname(DEFAULT_RULES_PATH), f"default_{region.lower()}.yaml")
    with open(path, encoding="utf-8") as f:
        return f.read()


def set_version(text: str, version: int) -> str:
    """Rewrite the top-level `version:` line, keeping comments intact."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("version:"):
            lines[i] = f"version: {version}"
            return "\n".join(lines) + "\n"
    return f"version: {version}\n" + text
