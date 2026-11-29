"""Source URL configuration data."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceConfig:
    """URLs for taxi zone and trip source data."""

    zone_url: str
    trip_base_url: str
