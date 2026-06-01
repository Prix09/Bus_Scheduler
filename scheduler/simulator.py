import heapq
from .models import Scenario, BusTimeline, Event, Bus, WorldConfig
from .cost import pick_next_bus

def get_distance(from_stop: str, to_stop: str, world: WorldConfig) -> float:
    # Map all stops to absolute position from Bengaluru (0 km)
    positions = {}
    curr = world.segments[0].from_stop
    positions[curr] = 0.0
    total = 0.0
    for seg in world.segments:
        total += seg.distance_km
        positions[seg.to_stop] = total
        
    if from_stop not in positions or to_stop not in positions:
        raise ValueError(f"Stop {from_stop} or {to_stop} is missing from route segments.")
        
    return abs(positions[from_stop] - positions[to_stop])

def get_next_stop(bus: Bus, current_stop: str) -> str:
    stops = [stop.station_id for stop in bus.charging_stops]
    
    if current_stop == bus.origin:
        return stops[0] if stops else bus.destination
        
    if current_stop not in stops:
        raise ValueError(f"Stop {current_stop} not found in path for bus {bus.id}")
        
    idx = stops.index(current_stop)
    if idx == len(stops) - 1:
        return bus.destination
    return stops[idx + 1]

def run_simulation(scenario: Scenario) -> dict[str, BusTimeline]:
    world = scenario.world
    weights = scenario.weights
    
    # Sim queues and state
    events = []
    station_queues = {s.id: [] for s in world.stations}
    
    # -1.0 means the charger slot is free
    chargers_free_at = {
        s.id: [-1.0] * s.chargers for s in world.stations
    }
    
    bus_map = {b.id: b for b in scenario.buses}
    timelines = {
        b.id: BusTimeline(
            bus_id=b.id,
            stops=[stop.station_id for stop in b.charging_stops],
            departure_time_min=b.departure_time_min
        ) for b in scenario.buses
    }
    
    # Start the simulation with all bus departures
    for bus in scenario.buses:
        heapq.heappush(events, Event(
            time_min=bus.departure_time_min,
            event_type='depart_origin',
            bus_id=bus.id
        ))
        
    while events:
        event = heapq.heappop(events)
        bus_id = event.bus_id
        bus = bus_map[bus_id]
        timeline = timelines[bus_id]
        
        if event.event_type == 'depart_origin':
            next_stop = get_next_stop(bus, bus.origin)
            dist = get_distance(bus.origin, next_stop, world)
            travel_t = (dist / world.speed_kmh) * 60.0
            
            if next_stop == bus.destination:
                heapq.heappush(events, Event(
                    time_min=event.time_min + travel_t,
                    event_type='arrive_destination',
                    bus_id=bus_id
                ))
            else:
                heapq.heappush(events, Event(
                    time_min=event.time_min + travel_t,
                    event_type='arrive_station',
                    bus_id=bus_id,
                    station_id=next_stop
                ))
                
        elif event.event_type == 'arrive_station':
            station_id = event.station_id
            timeline.arrived_at[station_id] = event.time_min
            
            # Update stop status
            for stop in bus.charging_stops:
                if stop.station_id == station_id:
                    stop.arrival_time_min = event.time_min
                    break
            
            # Find any free charger slot (-1.0)
            slots = chargers_free_at[station_id]
            free_idx = -1
            for idx, val in enumerate(slots):
                if val == -1.0:
                    free_idx = idx
                    break
                    
            if free_idx != -1:
                # Grab charger immediately
                end_time = event.time_min + world.charge_duration_min
                slots[free_idx] = end_time
                
                timeline.charge_start[station_id] = event.time_min
                timeline.wait_times[station_id] = 0.0
                
                for stop in bus.charging_stops:
                    if stop.station_id == station_id:
                        stop.charge_start = event.time_min
                        stop.wait_min = 0.0
                        break
                        
                heapq.heappush(events, Event(
                    time_min=end_time,
                    event_type='finish_charging',
                    bus_id=bus_id,
                    station_id=station_id
                ))
            else:
                # Queue up
                station_queues[station_id].append(bus)
                
        elif event.event_type == 'finish_charging':
            station_id = event.station_id
            timeline.charge_end[station_id] = event.time_min
            
            for stop in bus.charging_stops:
                if stop.station_id == station_id:
                    stop.charge_end = event.time_min
                    break
            
            # Identify which charger slot was freed
            slots = chargers_free_at[station_id]
            charger_idx = -1
            for idx, val in enumerate(slots):
                if abs(val - event.time_min) < 1e-9:
                    charger_idx = idx
                    break
            if charger_idx == -1:
                # Handle potential floating-point deviations
                charger_idx = min(range(len(slots)), key=lambda i: abs(slots[i] - event.time_min))
                
            # Send current bus to next stop or destination
            next_stop = get_next_stop(bus, station_id)
            dist = get_distance(station_id, next_stop, world)
            travel_t = (dist / world.speed_kmh) * 60.0
            
            if next_stop == bus.destination:
                heapq.heappush(events, Event(
                    time_min=event.time_min + travel_t,
                    event_type='arrive_destination',
                    bus_id=bus_id
                ))
            else:
                heapq.heappush(events, Event(
                    time_min=event.time_min + travel_t,
                    event_type='arrive_station',
                    bus_id=bus_id,
                    station_id=next_stop
                ))
                
            # Hand over charger to next queued bus
            queue = station_queues[station_id]
            if queue:
                next_bus = pick_next_bus(
                    waiting_queue=queue,
                    current_time_min=event.time_min,
                    all_timelines=timelines,
                    all_buses=bus_map,
                    weights=weights,
                    station_id=station_id
                )
                queue.remove(next_bus)
                
                wait_t = event.time_min - timelines[next_bus.id].arrived_at[station_id]
                end_time = event.time_min + world.charge_duration_min
                slots[charger_idx] = end_time
                
                timelines[next_bus.id].charge_start[station_id] = event.time_min
                timelines[next_bus.id].wait_times[station_id] = wait_t
                timelines[next_bus.id].total_wait_min += wait_t
                
                for stop in next_bus.charging_stops:
                    if stop.station_id == station_id:
                        stop.charge_start = event.time_min
                        stop.wait_min = wait_t
                        break
                        
                heapq.heappush(events, Event(
                    time_min=end_time,
                    event_type='finish_charging',
                    bus_id=next_bus.id,
                    station_id=station_id
                ))
            else:
                # Charger is now idle
                slots[charger_idx] = -1.0
                
        elif event.event_type == 'arrive_destination':
            timeline.destination_arrival_time_min = event.time_min
            
    return timelines
