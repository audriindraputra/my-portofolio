"""Reference data: real Indonesian cities/regencies and the map projection.

City names, provinces and approximate coordinates are public geography. The `tier`
only drives the synthetic generator (market size and how well the fictional
distributor has penetrated it); it says nothing about any real business.
"""

from typing import NamedTuple

ISLANDS = ("Sumatra", "Java", "Bali & Nusa Tenggara", "Kalimantan", "Sulawesi", "Maluku & Papua")


class City(NamedTuple):
    name: str
    province: str
    island: str
    lat: float
    lon: float
    tier: str


# tier: metro / large / mid / small -> market size and penetration.
#       untapped -> outlets exist in the market data, none registered.
#       late     -> first mapped in 2026 (white space in 2025).
#       unmapped -> no outlet mapped at all (white space).
CITIES = (
    City("Banda Aceh", "Aceh", "Sumatra", 5.55, 95.32, "mid"),
    City("Medan", "Sumatera Utara", "Sumatra", 3.59, 98.67, "large"),
    City("Pematangsiantar", "Sumatera Utara", "Sumatra", 2.96, 99.06, "small"),
    City("Padang", "Sumatera Barat", "Sumatra", -0.95, 100.35, "mid"),
    City("Bukittinggi", "Sumatera Barat", "Sumatra", -0.31, 100.37, "untapped"),
    City("Pekanbaru", "Riau", "Sumatra", 0.51, 101.45, "mid"),
    City("Batam", "Kepulauan Riau", "Sumatra", 1.05, 104.03, "mid"),
    City("Jambi", "Jambi", "Sumatra", -1.61, 103.61, "small"),
    City("Palembang", "Sumatera Selatan", "Sumatra", -2.99, 104.76, "large"),
    City("Bengkulu", "Bengkulu", "Sumatra", -3.80, 102.27, "late"),
    City("Bandar Lampung", "Lampung", "Sumatra", -5.43, 105.26, "mid"),
    City("Pangkalpinang", "Kepulauan Bangka Belitung", "Sumatra", -2.13, 106.11, "unmapped"),
    City("Jakarta Selatan", "DKI Jakarta", "Java", -6.26, 106.81, "metro"),
    City("Jakarta Barat", "DKI Jakarta", "Java", -6.17, 106.76, "metro"),
    City("Jakarta Timur", "DKI Jakarta", "Java", -6.23, 106.90, "metro"),
    City("Jakarta Utara", "DKI Jakarta", "Java", -6.13, 106.87, "large"),
    City("Jakarta Pusat", "DKI Jakarta", "Java", -6.18, 106.83, "large"),
    City("Kota Tangerang", "Banten", "Java", -6.18, 106.63, "large"),
    City("Tangerang Selatan", "Banten", "Java", -6.29, 106.72, "large"),
    City("Serang", "Banten", "Java", -6.12, 106.15, "small"),
    City("Kota Bekasi", "Jawa Barat", "Java", -6.24, 106.99, "large"),
    City("Kota Depok", "Jawa Barat", "Java", -6.40, 106.82, "mid"),
    City("Kota Bogor", "Jawa Barat", "Java", -6.60, 106.80, "mid"),
    City("Kota Bandung", "Jawa Barat", "Java", -6.92, 107.61, "metro"),
    City("Cirebon", "Jawa Barat", "Java", -6.71, 108.56, "small"),
    City("Tasikmalaya", "Jawa Barat", "Java", -7.33, 108.22, "untapped"),
    City("Semarang", "Jawa Tengah", "Java", -6.97, 110.42, "large"),
    City("Surakarta", "Jawa Tengah", "Java", -7.57, 110.82, "mid"),
    City("Banyumas", "Jawa Tengah", "Java", -7.42, 109.23, "small"),
    City("Tegal", "Jawa Tengah", "Java", -6.87, 109.14, "untapped"),
    City("Yogyakarta", "DI Yogyakarta", "Java", -7.80, 110.37, "mid"),
    City("Sleman", "DI Yogyakarta", "Java", -7.72, 110.36, "mid"),
    City("Surabaya", "Jawa Timur", "Java", -7.26, 112.75, "metro"),
    City("Malang", "Jawa Timur", "Java", -7.98, 112.63, "mid"),
    City("Sidoarjo", "Jawa Timur", "Java", -7.45, 112.72, "mid"),
    City("Kediri", "Jawa Timur", "Java", -7.82, 112.01, "small"),
    City("Jember", "Jawa Timur", "Java", -8.17, 113.70, "untapped"),
    City("Denpasar", "Bali", "Bali & Nusa Tenggara", -8.65, 115.22, "large"),
    City("Badung", "Bali", "Bali & Nusa Tenggara", -8.58, 115.18, "mid"),
    City("Mataram", "Nusa Tenggara Barat", "Bali & Nusa Tenggara", -8.58, 116.12, "small"),
    City("Kupang", "Nusa Tenggara Timur", "Bali & Nusa Tenggara", -10.18, 123.61, "late"),
    City("Pontianak", "Kalimantan Barat", "Kalimantan", -0.03, 109.33, "small"),
    City("Palangka Raya", "Kalimantan Tengah", "Kalimantan", -2.21, 113.92, "untapped"),
    City("Banjarmasin", "Kalimantan Selatan", "Kalimantan", -3.32, 114.59, "small"),
    City("Balikpapan", "Kalimantan Timur", "Kalimantan", -1.24, 116.85, "mid"),
    City("Samarinda", "Kalimantan Timur", "Kalimantan", -0.50, 117.15, "small"),
    City("Tarakan", "Kalimantan Utara", "Kalimantan", 3.30, 117.63, "unmapped"),
    City("Makassar", "Sulawesi Selatan", "Sulawesi", -5.15, 119.43, "large"),
    City("Manado", "Sulawesi Utara", "Sulawesi", 1.47, 124.84, "small"),
    City("Palu", "Sulawesi Tengah", "Sulawesi", -0.90, 119.87, "untapped"),
    City("Kendari", "Sulawesi Tenggara", "Sulawesi", -3.99, 122.51, "late"),
    City("Gorontalo", "Gorontalo", "Sulawesi", 0.54, 123.06, "unmapped"),
    City("Ambon", "Maluku", "Maluku & Papua", -3.70, 128.18, "untapped"),
    City("Ternate", "Maluku Utara", "Maluku & Papua", 0.79, 127.38, "unmapped"),
    City("Jayapura", "Papua", "Maluku & Papua", -2.53, 140.72, "small"),
    City("Sorong", "Papua Barat Daya", "Maluku & Papua", -0.88, 131.26, "unmapped"),
)

# Equirectangular projection of the map frame. Near the equator the distortion is
# negligible, so plain lon/lat scaling is honest enough for a city-level bubble map.
LON_MIN, LON_MAX = 94.0, 142.0
LAT_MIN, LAT_MAX = -11.5, 6.7
MAP_WIDTH = 1000.0
MAP_HEIGHT = round(MAP_WIDTH * (LAT_MAX - LAT_MIN) / (LON_MAX - LON_MIN), 1)


def project(lon: float, lat: float) -> tuple[float, float]:
    x = (lon - LON_MIN) / (LON_MAX - LON_MIN) * MAP_WIDTH
    y = (LAT_MAX - lat) / (LAT_MAX - LAT_MIN) * MAP_HEIGHT
    return round(x, 1), round(y, 1)
