from .models import Bus, Weights

def compute_priority_score(
    bus: Bus,
    current_time_min: float,
    all_timelines: dict,
    all_buses: dict,
    weights: Weights,
    station_id: str
):
    timeline = all_timelines[bus.id]
    
    # How long this specific bus has been waiting at this station
    arrived_at_time = timeline.arrived_at.get(station_id, current_time_min)
    individual_score = current_time_min - arrived_at_time
    
    # Average delay across all buses of this operator's fleet
    operator_buses = [
        t for bid, t in all_timelines.items()
        if all_buses[bid].operator == bus.operator
    ]
    operator_score = (
        sum(t.total_wait_min for t in operator_buses) / max(len(operator_buses), 1)
    )
    
    # Total delay accumulated by this bus so far across all its stops
    overall_score = timeline.total_wait_min
    
    # Future priority bus rule integration
    priority_val = 1.0 if getattr(bus, 'is_priority', False) else 0.0
    w_priority = getattr(weights, 'priority', 0.0)
    
    total_score = (
        (weights.individual * individual_score) +
        (weights.operator * operator_score) +
        (weights.overall * overall_score) +
        (w_priority * priority_val)
    )
    
    return total_score

def pick_next_bus(
    waiting_queue: list[Bus],
    current_time_min: float,
    all_timelines: dict,
    all_buses: dict,
    weights: Weights,
    station_id: str
) -> Bus:
    """Selects the next bus to charge from the waiting queue using the priority score.
    Ties are broken alphabetically by bus ID.
    """
    scored = []
    for bus in waiting_queue:
        score = compute_priority_score(
            bus=bus,
            current_time_min=current_time_min,
            all_timelines=all_timelines,
            all_buses=all_buses,
            weights=weights,
            station_id=station_id
        )
        scored.append((score, bus))
        
    # Sort by score descending (highest first) and break ties alphabetically by Bus ID
    scored.sort(key=lambda x: (-x[0], x[1].id))
    
    return scored[0][1]
