"""Reference lists for the synthetic factory: plants, machines, products, storage areas.

Products are named by category and number, machines by stage and number, and planners by
number only, so no name refers to a real product, asset or person.
"""

PLANTS = {"Plant 1": 0.65, "Plant 2": 0.35}  # share of process orders
STAGES = ("Mixing", "Filling", "Packing")  # in process order

# Machines per stage and plant, with shifts per weekday and standard output (units/hour).
MACHINES = {
    "Mixing": {"Plant 1": [3, 3, 3, 2], "Plant 2": [3, 2]},
    "Filling": {"Plant 1": [3, 3, 3, 3, 2, 2], "Plant 2": [3, 3, 2, 2]},
    "Packing": {"Plant 1": [3, 3, 3, 2, 2], "Plant 2": [3, 3, 2]},
}
STAGE_RATE = {"Mixing": 450, "Filling": 310, "Packing": 340}
STAGE_CODE = {"Mixing": "MX", "Filling": "FL", "Packing": "PK"}

PRODUCT_CATEGORIES = {
    "Facial cleanser": 9,
    "Toner": 7,
    "Serum": 10,
    "Moisturizer": 9,
    "Sunscreen": 8,
    "Body care": 7,
    "Hair care": 6,
}

# Where leftover components wait before they go back to the warehouse.
STORAGE_AREAS = {
    "PR10": "Mixing staging",
    "PR20": "Filling staging",
    "PR30": "Packing staging",
}
PLANNERS = [f"Planner {n:02d}" for n in range(1, 7)]
