import json
from .models import Scenario, WorldConfig, Weights, Segment, Station, Bus, ChargingStop

def time_str_to_minutes(time_str: str, base_time_str: str = "19:00") -> float:
    # Convert HH:MM to minutes from base_time_str, handling overnight wrap-around
    h, m = map(int, time_str.split(':'))
    base_h, base_m = map(int, base_time_str.split(':'))
    
    diff_h = h - base_h
    if diff_h < -12:
        diff_h += 24
    elif diff_h > 12:
        diff_h -= 24
        
    return float(diff_h * 60 + (m - base_m))

def minutes_to_time_str(minutes: float, base_time_str: str = "19:00") -> str:
    # Convert minutes back to HH:MM format
    base_h, base_m = map(int, base_time_str.split(':'))
    total_mins = int(round(base_h * 60 + base_m + minutes))
    h = (total_mins // 60) % 24
    m = total_mins % 60
    return f"{h:02d}:{m:02d}"

def load_scenario(filepath: str) -> Scenario:
    # Parse a scenario JSON file into our models
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    sec_data = data["scenario"]
    world_data = data["world"]
    weights_data = data["weights"]
    buses_data = data["buses"]
    
    stations = []
    for s in world_data["stations"]:
        stations.append(Station(
            id=s["id"],
            name=s["name"],
            distance_from_bengaluru_km=float(s["distance_from_bengaluru_km"]),
            chargers=int(s["chargers"]),
            charger_type=s["charger_type"],
            electricity_cost_per_kwh=float(s["electricity_cost_per_kwh"]),
            operational=bool(s["operational"])
        ))
        
    segments = []
    for seg in world_data["segments"]:
        segments.append(Segment(
            from_stop=seg["from"],
            to_stop=seg["to"],
            distance_km=float(seg["distance_km"])
        ))
        
    world = WorldConfig(
        speed_kmh=float(world_data["speed_kmh"]),
        battery_range_km=float(world_data["battery_range_km"]),
        charge_duration_min=float(world_data["charge_duration_min"]),
        base_time=world_data["base_time"],
        endpoints=world_data["endpoints"],
        segments=segments,
        stations=stations
    )
    
    weights = Weights(
        individual=float(weights_data.get("individual", 1.0)),
        operator=float(weights_data.get("operator", 1.0)),
        overall=float(weights_data.get("overall", 1.0)),
        priority=float(weights_data.get("priority", 0.0))
    )
    
    buses = []
    base_time = world.base_time
    for b in buses_data:
        buses.append(Bus(
            id=b["id"],
            operator=b["operator"],
            direction=b["direction"],
            origin=b["origin"],
            destination=b["destination"],
            departure_time_min=time_str_to_minutes(b["departure_time"], base_time),
            is_priority=bool(b.get("is_priority", False)),
            passenger_count=b.get("passenger_count"),
            driver_id=b.get("driver_id"),
            charging_stops=[]
        ))
        
    return Scenario(
        id=int(sec_data["id"]),
        name=sec_data["name"],
        description=sec_data["description"],
        tags=sec_data.get("tags", []),
        world=world,
        weights=weights,
        buses=buses
    )
