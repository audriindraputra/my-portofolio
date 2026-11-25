"""Reference lists for the synthetic warehouse.

Materials are named by category and number, suppliers are not named at all, and storage
areas are generic, so no name refers to a real product, place or company.
"""

# Material type: (SAP type, categories, materials per category, unit price range in IDR)
MATERIAL_TYPES = {
    "Raw material": ("ZRAW", ("Emollients", "Humectants", "Actives", "Surfactants",
                              "Preservatives", "Fragrances"), 9, (40_000, 900_000)),
    "Packaging": ("ZPAC", ("Bottles", "Jars", "Tubes", "Caps & pumps", "Cartons", "Labels"),
                  8, (800, 9_000)),
    "Finished goods": ("ZFGS", ("Serum", "Toner", "Moisturizer", "Sunscreen", "Cleanser"),
                       8, (35_000, 180_000)),
}  # fmt: skip

SHELF_LIFE_MONTHS = {"Raw material": (24, 36), "Packaging": (36, 60), "Finished goods": (24, 36)}
RETEST_MONTHS = 12  # raw materials are re-tested a year after receipt

# Activity types grouped the way the dashboard shows them.
ACTIVITY_TYPES = {
    "Goods Receipt": ("Receiving", 0.30),
    "Goods Issue": ("Issuing", 0.28),
    "GI Customer": ("Issuing", 0.16),
    "GI RF": ("Issuing", 0.12),
    "Return Customer": ("Returns", 0.05),
    "IDN": ("Returns", 0.06),
    "Cancel": ("Cancelled", 0.03),
}

# Storage area: (bins, how full it usually runs)
STORAGE_AREAS = {
    "Raw material store": (320, 0.82),
    "Packaging store": (420, 0.9),
    "Finished goods store": (360, 0.74),
    "Cold room": (60, 0.95),
    "Quarantine": (80, 0.55),
    "Hazardous store": (40, 0.62),
}
