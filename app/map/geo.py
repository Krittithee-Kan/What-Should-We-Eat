"""WGS84 validation and short-distance geodesy (coordinates are lat, lon)."""
import math

# Centroid of OSM campus boundary way/168814194, verified against campus map.
CENTER = (13.79437473, 100.32180011)
RADIUS_KM = 10


def coordinate(lat, lon):
    if isinstance(lat, bool) or isinstance(lon, bool):
        raise ValueError("Coordinates must be numbers")
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        raise ValueError("Coordinates must be numeric WGS84 values")
    if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Invalid WGS84 coordinates")
    return float(lat), float(lon)


def distance(a, b):
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dlat, dlon = lat2 - lat1, math.radians(b[1] - a[1])
    h = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    return 6371.0088 * 2 * math.asin(min(1, math.sqrt(h)))
