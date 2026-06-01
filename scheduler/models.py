from dataclasses import dataclass, field
from typing import List, Dict, Optional

@dataclass
class Station:
    id: str
    name: str
    distance_from_bengaluru_km: float
    chargers: int
    charger_type: str
    electricity_cost_per_kwh: float
    operational: bool

@dataclass
class ChargingStop:
    station_id: str
    arrival_time_min: float = 0.0
    wait_min: float = 0.0
    charge_start: float = 0.0
    charge_end: float = 0.0

@dataclass
class Bus:
    id: str
    operator: str
    direction: str
    origin: str
    destination: str
    departure_time_min: float
    is_priority: bool
    passenger_count: Optional[int] = None
    driver_id: Optional[str] = None
    charging_stops: list[ChargingStop] = field(default_factory=list)

@dataclass
class BusTimeline:
    bus_id: str
    stops: list[str]
    departure_time_min: float
    arrived_at: dict[str, float] = field(default_factory=dict)       # station_id -> arrival_time_min
    charge_start: dict[str, float] = field(default_factory=dict)     # station_id -> charge_start_min
    charge_end: dict[str, float] = field(default_factory=dict)       # station_id -> charge_end_min
    wait_times: dict[str, float] = field(default_factory=dict)       # station_id -> wait_min
    destination_arrival_time_min: Optional[float] = None
    total_wait_min: float = 0.0

@dataclass
class Event:
    time_min: float
    event_type: str  # 'depart_origin', 'arrive_station', 'finish_charging', 'arrive_destination'
    bus_id: str
    station_id: Optional[str] = None

    def __lt__(self, other: 'Event') -> bool:
        if abs(self.time_min - other.time_min) > 1e-9:
            return self.time_min < other.time_min
        # Tie break: alphabetically by event_type, then by bus_id
        if self.event_type != other.event_type:
            return self.event_type < other.event_type
        return self.bus_id < other.bus_id

@dataclass
class Weights:
    individual: float
    operator: float
    overall: float
    priority: float = 0.0  # Added for future-proofing

@dataclass
class Segment:
    from_stop: str
    to_stop: str
    distance_km: float

@dataclass
class WorldConfig:
    speed_kmh: float
    battery_range_km: float
    charge_duration_min: float
    base_time: str
    endpoints: dict[str, str]
    segments: list[Segment]
    stations: list[Station]

@dataclass
class Scenario:
    id: int
    name: str
    description: str
    tags: list[str]
    world: WorldConfig
    weights: Weights
    buses: list[Bus]
