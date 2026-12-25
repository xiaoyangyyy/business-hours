"""Map OSM tags to the atlas business types."""

from __future__ import annotations

WANTED = {
    "Supermarket",
    "Convenience",
    "Cafe",
    "Restaurant",
    "Pharmacy",
    "Bank",
    "Hospital",
    "ShoppingMall",
    "Gym",
    "Fuel",
    "Library",
    "PostOffice",
    "Government",
    "Hairdresser",
}


def business_type(tags: dict) -> str | None:
    shop = (tags.get("shop") or "").strip().lower()
    amenity = (tags.get("amenity") or "").strip().lower()
    leisure = (tags.get("leisure") or "").strip().lower()
    healthcare = (tags.get("healthcare") or "").strip().lower()
    office = (tags.get("office") or "").strip().lower()
    tourism = (tags.get("tourism") or "").strip().lower()

    if shop == "supermarket":
        return "Supermarket"
    if shop == "convenience":
        return "Convenience"
    if amenity == "cafe" or shop == "coffee":
        return "Cafe"
    if amenity in {"restaurant", "fast_food", "food_court"}:
        return "Restaurant"
    if amenity == "pharmacy" or shop in {"chemist", "pharmacy"} or healthcare == "pharmacy":
        return "Pharmacy"
    if amenity == "bank":
        return "Bank"
    if amenity in {"hospital", "clinic", "doctors"} or healthcare in {
        "hospital",
        "clinic",
        "doctor",
        "centre",
        "center",
    }:
        return "Hospital"
    if shop in {"mall", "department_store"}:
        return "ShoppingMall"
    if leisure in {"fitness_centre", "sports_centre"} or amenity == "gym":
        return "Gym"
    if amenity == "fuel":
        return "Fuel"
    if amenity == "library":
        return "Library"
    if amenity == "post_office":
        return "PostOffice"
    if amenity in {"townhall", "courthouse"} or office == "government":
        return "Government"
    if shop in {"hairdresser", "beauty"}:
        return "Hairdresser"
    if tourism == "museum":
        return None
    return None
