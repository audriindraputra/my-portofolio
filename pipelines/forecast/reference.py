"""Reference lists for the synthetic beauty product range and its sales channels.

Products are named by category and number, so no name refers to a real product.
"""

# Product category: number of finished-good materials in it.
CATEGORIES = {
    "Facial cleanser": 14,
    "Toner": 12,
    "Serum": 16,
    "Moisturizer": 15,
    "Sunscreen": 13,
    "Body care": 12,
    "Hair care": 10,
    "Lip care": 8,
}

# Channel: share of an average material's volume.
CHANNELS = {
    "Beauty clinic": 0.3,
    "Pharmacy": 0.2,
    "Modern trade": 0.2,
    "E-commerce": 0.2,
    "Beauty retail": 0.1,
}

ABC_CLASSES = ("A", "B", "C")

# Lebaran moves through the calendar; demand peaks in its month and the one before.
LEBARAN_MONTH = {2023: 4, 2024: 4, 2025: 3, 2026: 3}
