"""Reference lists for the synthetic clinic network.

Clinic names are the real neighbourhoods or cities they sit in; the network itself is
fictional, so no name refers to a real clinic.
"""

AREAS = {
    "Greater Jakarta": (
        "Kemang", "Pondok Indah", "Kelapa Gading", "Menteng", "Senayan", "Puri Indah", "Pluit",
        "Cibubur", "Bintaro", "Alam Sutera", "Gading Serpong", "BSD", "Summarecon Bekasi",
        "Grand Wisata", "Margonda", "Bogor Pajajaran", "Cikarang", "Tebet", "Sunter",
        "Cempaka Putih", "Kebayoran Baru", "Rawamangun", "Cinere", "Karawaci", "Tanjung Duren",
        "Kuningan",
    ),
    "West Java": (
        "Bandung Dago", "Bandung Buah Batu", "Bandung Pasteur", "Bandung Antapani", "Cimahi",
        "Cirebon", "Tasikmalaya", "Sukabumi", "Garut", "Karawang", "Purwakarta", "Subang",
    ),
    "Central Java & DIY": (
        "Semarang Pandanaran", "Semarang Banyumanik", "Solo Slamet Riyadi", "Solo Baru",
        "Yogyakarta Kaliurang", "Yogyakarta Seturan", "Magelang", "Purwokerto", "Tegal",
        "Pekalongan", "Kudus", "Salatiga",
    ),
    "East Java & Bali": (
        "Surabaya Darmo", "Surabaya Galaxy", "Surabaya Pakuwon", "Sidoarjo", "Malang Ijen",
        "Malang Soekarno-Hatta", "Kediri", "Madiun", "Jember", "Gresik", "Denpasar Renon",
        "Denpasar Teuku Umar", "Kuta", "Mojokerto", "Banyuwangi",
    ),
    "Sumatra": (
        "Medan Ringroad", "Medan Setiabudi", "Pekanbaru", "Palembang", "Palembang Demang",
        "Padang", "Batam", "Jambi", "Bandar Lampung", "Bengkulu", "Banda Aceh", "Pangkal Pinang",
    ),
    "Kalimantan & Sulawesi": (
        "Makassar Pettarani", "Makassar Panakkukang", "Manado", "Balikpapan", "Samarinda",
        "Banjarmasin", "Pontianak", "Palu", "Kendari", "Palangkaraya",
    ),
}  # fmt: skip

# Clinic formats with their share of the network and how much audit scope each carries
# (a flagship runs pharmacy, treatment rooms and membership; an express counter far less).
CLINIC_TYPES = {"Flagship": (0.15, 1.3), "Standard": (0.6, 1.0), "Express": (0.25, 0.7)}

# The six audit scopes, with the mean number of findings a typical audit raises in each.
FINDING_TYPES = {
    "Pharmacy": 1.15,
    "Cash management": 0.95,
    "Health & safety": 0.85,
    "Membership": 0.7,
    "Medical": 0.6,
    "Regulatory": 0.45,
}
