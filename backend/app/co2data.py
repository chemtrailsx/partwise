"""Where each part's CO2 figure comes from.

The numbers themselves live in the parts catalogue (seed.PARTS -> parts.new_co2_kg) and in
rules.yaml (co2.remanufactured_by_part). This module only records the citation for each one,
so the site can show exactly which figures are published and which are PartWise estimates.
"""
from __future__ import annotations

SOURCES = {
    "VRA": {
        "label": "VRA 2024",
        "title": "Carbon Emission Savings from Green Reclaimed Vehicle Parts, V2 (Vehicle Recyclers' Association, "
                 "research by JEL Consulting, August 2024). Table of emissions avoided per green part, car column; "
                 "covers material processing, production, distribution and disposal of the new OEM part, minus "
                 "extraction of the used part. Ecoinvent emission factors.",
        "url": "https://www.vracertification.org.uk/wp-content/uploads/2024/08/VRA-CARBON-EMISSION-SAVINGS-REPORT-1-20-08-24-LOW-RES.pdf",
    },
    "BORG": {
        "label": "BORG Automotive LCA 2023",
        "title": "BORG Automotive Reman life-cycle assessments by Linköping University (ISO 14040/14044, critically "
                 "reviewed by SustainX, Ecoinvent 3.8): one product number per group, new vs remanufactured.",
        "url": "https://borgautomotive-reman.com/environmental-benefits/lca-results/",
    },
    "EST": {
        "label": "PartWise estimate",
        "title": "No published per-part figure found. Placeholder estimate, to be replaced with the carmaker's "
                 "or supplier's own LCA data.",
        "url": None,
    },
}

# part_id -> (source of the new-part figure, what the source calls the item, note)
PART_SOURCES: dict[str, tuple[str, str, str]] = {
    "ALT-2290": ("VRA", "Alternator", ""),
    "STM-1180": ("VRA", "Starter motor", ""),
    "ACC-5510": ("VRA", "A/C compressor", ""),
    "RAD-7020": ("VRA", "Radiator (coolant)", ""),
    "WPM-3310": ("EST", "", "Not in the VRA table"),
    "TRB-9900": ("VRA", "Turbocharger", "BORG's own turbo LCA puts a new turbo at 15.9 kg: studies differ a lot for this part"),
    "INJ-4410": ("VRA", "Fuel injector", ""),
    "GBX-6000": ("VRA", "Transmission/gearbox", ""),
    "ECU-8100": ("VRA", "ECU", ""),
    "INF-2500": ("VRA", "Radio/CD/stereo head unit", ""),
    "CLU-1500": ("VRA", "Speedometer/instrument cluster", ""),
    "PWM-0340": ("VRA", "Door window motor/regulator, front", "VRA figure includes the regulator"),
    "WPR-0260": ("VRA", "Wiper motor, front (motor only)", ""),
    "HLA-9500": ("VRA", "Headlamp", ""),
    "MIR-4200": ("VRA", "Door mirror", ""),
    "BMP-7800": ("VRA", "Bumper, front", ""),
    "DRP-1450": ("VRA", "Door, front", ""),
    "BRK-PAD-F": ("EST", "", "Not in the VRA table; pads are always fitted new"),
    "BRK-DSC-F": ("EST", "", "Not in the VRA table; safety part, fitted new"),
    "STR-2400": ("VRA", "Steering box/rack", ""),
    "ABG-2100": ("VRA", "Driver's airbag", "Safety part, fitted new"),
    "SHK-4800": ("EST", "", "VRA only lists the complete suspension leg (shock + spring, 40.4 kg)"),
}

# What BORG's LCAs report for remanufactured vs new (kg CO2e where published, else % saved).
BORG_REMAN = {
    "ALT-2290": "62 kg new vs 11.5 kg reman (−82%)",
    "STM-1180": "30.5 kg new vs 7.1 kg reman (−77%)",
    "TRB-9900": "15.9 kg new vs 10.8 kg reman (−32%)",
    "ACC-5510": "−76% vs new",
    "STR-2400": "−78% vs new",
}
