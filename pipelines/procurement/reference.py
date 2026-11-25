"""Reference lists for the synthetic supplier base.

Material categories follow SAP's standard material types. Suppliers are numbered, not
named, so no name can be mistaken for a real company.
"""

# name: (SAP material type, share of PO lines, lead time in days, order quantity range)
CATEGORIES = {
    "Raw material": ("ZRAW", 0.4, 21, (200, 4000)),
    "Packaging material": ("ZPAC", 0.35, 14, (1000, 20000)),
    "Procured finished goods": ("ZPFG", 0.15, 35, (100, 2000)),
    "Finished goods": ("ZFGS", 0.1, 28, (100, 1500)),
}

# Suppliers per category; each supplier delivers one category.
SUPPLIERS_PER_CATEGORY = {
    "Raw material": 10,
    "Packaging material": 9,
    "Procured finished goods": 5,
    "Finished goods": 4,
}
