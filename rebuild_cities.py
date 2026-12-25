"""Rebuild city atlas and status from the current stores table."""

from build import city_atlas
from pathlib import Path

if __name__ == "__main__":
    city_atlas(Path(r"E:\business-hours-data\stores.parquet"))
