# System Architecture Document

This document describes the design decisions, data structures, future-proofing mechanisms, and system assumptions of the Bus Charging Scheduler.


## 1. Core Framework Choice

The scheduling system is designed as a **Discrete-Event Simulation (DES)** using Python's min-heap priority queue (`heapq` module) instead of a time-stepped (tick-by-tick) approach.

### Why Discrete-Event Simulation is the Right Fit:
- **Efficiency**: Time advances instantly from one event to the next. In a 9-hour journey, the scheduler skips idle minutes, executing in milliseconds.
- **Precision**: Fractional times (due to speed-distance math) are simulated exactly without rounding errors introduced by discrete "ticks".
- **Scalability**: Handles arbitrary numbers of buses, stations, and events natively. The ordering of event executions remains strictly deterministic.
- **Queueing Naturals**: Operations like charger acquisition and queue waiting map directly to events (`arrive_station`, `finish_charging`), allowing for clear wait tracking.


## 2. Data Structure Design & JSON Schema

The configuration files use a 5-block JSON layout to decouple business logic from physical constraints.

### The Five Blocks:
1. `scenario`: Meta-information for rendering and UI tagging.
2. `world`: Definitive route layout (distances, segments, operational status) and constants.
3. `weights`: Multipliers for queue decision scoring.
4. `operators`: Registries of active transport operators.
5. `buses`: List of scheduled bus journeys.

### Future-Proofing Table

| Future Change | How Design Handles It | Code Change Required? |
|---|---|---|
| Add a 2nd charger at Station B | Increase `chargers` count under Station B in JSON. | None — simulator manages dynamic charger pools. |
| Add a new station between B and C | Insert the new station and segment in JSON. | None — positions are computed dynamically. |
| New operator added | Add the operator object to `operators` registry in JSON. | None — operators are processed as generic string IDs. |
| Priority buses jump queue | Set `is_priority: true` on the bus, and add the priority term to the cost weights. | Minimal (one line in `cost.py`). |
| Time-of-day electricity rates | Add pricing schedules in JSON stations. | None in simulator. |
| Station goes offline | Set `operational: false` on station. | Minimal check in planner. |
| Speed varies per bus | Add `speed_kmh` directly on the bus object in JSON. | Small fallback check in travel calculation. |
| Multiple routes share stations | Station queues are station-centric, supporting shared routes. | None. |
| Change scheduling weights | Edit numbers inside the scenario `weights` block. | None — loaded dynamically. |
| Driver shift limit rules | Use `driver_id` field on the bus to check shift states in `cost.py`. | Small addition to cost calculations. |
| 50 buses instead of 20 | Add more entries to the `buses` list in JSON. | None. |


## 3. Dynamic Distance Calculations

To ensure changes to segment distances or station positions don't break the logic, we compute stop-to-stop distances dynamically using the segments coordinates:
```python
def get_distance(from_stop: str, to_stop: str, world: WorldConfig) -> float:
    positions = {}
    curr = world.segments[0].from_stop
    positions[curr] = 0.0
    curr_dist = 0.0
    for seg in world.segments:
        curr_dist += seg.distance_km
        positions[seg.to_stop] = curr_dist
    return abs(positions[from_stop] - positions[to_stop])
```


## 4. Priority Queue Scoring & Extension Snippets

### Weight Change Example (JSON-Only)
Weights are loaded and fed directly to `cost.py`. To prioritize operator fairness over individual wait times, simply update the JSON:
```json
"weights": {
  "individual": 1.0,
  "operator": 2.0,
  "overall": 1.0
}
```

### New Scheduling Rule Example (Priority Bus)
To introduce a rule that lets priority buses jump the queue:
```python
# In scheduler/cost.py inside compute_priority_score():
priority_val = 1.0 if getattr(bus, 'is_priority', False) else 0.0
w_priority = getattr(weights, 'priority', 0.0)

total_score = (
    (weights.individual * individual_score) +
    (weights.operator * operator_score) +
    (weights.overall * overall_score) +
    (w_priority * priority_val)  # <-- Added priority weight term
)
```


## 5. Documented Assumptions

- **Symmetric Travel Speeds**: Buses travel at a constant speed defined by `world.speed_kmh` regardless of topography or direction.
- **Endpoint Chargers**: Origin and destination stations (Bengaluru and Kochi) are assumed to have unlimited chargers. Endpoint charging is not simulated.
- **Fixed Stop Routing**: Buses will only attempt to charge at stations assigned by the planner; they do not dynamically deviate from their plans.
- **Determinism**: Ties in priority score sorting are broken alphabetically by bus ID (`bus_id`).
