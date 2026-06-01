from .models import Scenario, Bus, ChargingStop

VALID_BK_PLANS = [
    ['A', 'C'],    
    ['B', 'C'],   
    ['B', 'D'],    
    ['A', 'B', 'C'], ['A', 'B', 'D'], ['A', 'C', 'D'], ['B', 'C', 'D'],
    ['A', 'B', 'C', 'D']
]

VALID_KB_PLANS = [
    ['D', 'B'],   
    ['C', 'B'],    
    ['C', 'A'],   
    ['D', 'C', 'B'], ['D', 'C', 'A'], ['D', 'B', 'A'], ['C', 'B', 'A'],
    ['D', 'C', 'B', 'A']
]

def assign_plans(scenario: Scenario, use_intelligent: bool = False):
    """Assigns charging stops to each bus. Default uses hardcoded stops.
    Intelligent mode uses a greedy congestion-aware heuristic.
    """
    speed = scenario.world.speed_kmh
    charge_len = scenario.world.charge_duration_min
    
    # Map stop names to cumulative distance along the route
    dist_map = {}
    current = scenario.world.segments[0].from_stop
    dist_map[current] = 0.0
    total = 0.0
    for seg in scenario.world.segments:
        total += seg.distance_km
        dist_map[seg.to_stop] = total
        
    def get_dist(s1, s2):
        return abs(dist_map[s1] - dist_map[s2])

    # Simple base scenario fallback
    if not use_intelligent:
        for bus in scenario.buses:
            plan = ['A', 'C'] if bus.direction == 'BK' else ['D', 'B']
            bus.charging_stops = [ChargingStop(station_id=s) for s in plan]
        return scenario.buses

    # Dynamic lookup for next free charger time slots
    chargers_free_at = {
        s.id: [0.0] * s.chargers for s in scenario.world.stations
    }
    
    # Process buses sequentially by departure time to simulate charger booking
    for bus in sorted(scenario.buses, key=lambda b: b.departure_time_min):
        candidates = VALID_BK_PLANS if bus.direction == 'BK' else VALID_KB_PLANS
        best_plan = None
        best_cost = float('inf')
        
        for plan in candidates:
            t = bus.departure_time_min
            loc = bus.origin
            
            # Temporary state for tracking chargers
            temp_state = {sid: list(times) for sid, times in chargers_free_at.items()}
            
            for stop in plan:
                d = get_dist(loc, stop)
                travel_t = (d / speed) * 60.0
                arr_t = t + travel_t
                
                # Pick the charger that becomes free earliest
                free_slots = temp_state[stop]
                earliest = min(free_slots)
                start_c = max(arr_t, earliest)
                end_c = start_c + charge_len
                
                # Update temporary timeline for this charger
                idx = free_slots.index(earliest)
                free_slots[idx] = end_c
                
                t = end_c
                loc = stop
                
            # Finish journey to final dest
            t += (get_dist(loc, bus.destination) / speed) * 60.0
            
            journey_time = t - bus.departure_time_min
            # Small penalty for stop counts to keep it efficient unless wait is high
            cost = journey_time + 10.0 * len(plan)
            
            if cost < best_cost:
                best_cost = cost
                best_plan = plan
                
        # Commit the winner
        bus.charging_stops = [ChargingStop(station_id=s) for s in best_plan]
        
        # Lock in the charger time slots for real
        t = bus.departure_time_min
        loc = bus.origin
        for stop in best_plan:
            d = get_dist(loc, stop)
            travel_t = (d / speed) * 60.0
            arr_t = t + travel_t
            
            slots = chargers_free_at[stop]
            earliest = min(slots)
            start_c = max(arr_t, earliest)
            end_c = start_c + charge_len
            
            idx = slots.index(earliest)
            slots[idx] = end_c
            
            t = end_c
            loc = stop
            
    return scenario.buses
