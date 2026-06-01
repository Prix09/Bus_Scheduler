import streamlit as st
import pandas as pd
import os

from scheduler.loader import load_scenario, minutes_to_time_str
from scheduler.planner import assign_plans
from scheduler.simulator import run_simulation, get_distance

st.set_page_config(
    page_title="Bus Charging Scheduler",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
    <style>
    /* Premium typography and theme polish */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    
    .main-title {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    
    .subtitle {
        font-size: 1rem;
        color: #64748B;
        margin-bottom: 2rem;
    }
    
    .scenario-header {
        background-color: #F8FAFC;
        padding: 1.5rem;
        border-radius: 8px;
        border-left: 5px solid #3B82F6;
        margin-bottom: 2rem;
    }
    
    .scenario-title {
        font-size: 1.25rem;
        font-weight: 600;
        color: #0F172A;
        margin-bottom: 0.5rem;
    }
    
    .scenario-desc {
        color: #475569;
        font-size: 0.95rem;
        line-height: 1.5;
    }
    
    .station-card-title {
        font-size: 1.1rem;
        font-weight: 600;
        color: #1E293B;
        margin-top: 1.5rem;
        margin-bottom: 0.5rem;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">BUS CHARGING SCHEDULER</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Bengaluru ⇄ Kochi Route Charging Schedule Optimization Engine</div>', unsafe_allow_html=True)

scenario_options = {
    1: "Scenario 1: Even Spacing (Baseline)",
    2: "Scenario 2: Bunched Start (High Contention)",
    3: "Scenario 3: Asymmetric Load (Uneven Direction)",
    4: "Scenario 4: Operator Heavy (Special Weights)",
    5: "Scenario 5: Worst Case Convergence"
}

selected_id = st.selectbox(
    "Select Simulation Scenario",
    options=list(scenario_options.keys()),
    format_func=lambda x: scenario_options[x]
)

use_intelligent = st.toggle(
    "Enable Intelligent Load-Balancing Planner",
    value=False,
    help="Optimizes charging stops dynamically using a look-ahead heuristic to spread queue loads across Stations A, B, C, and D based on real-time contention."
)

@st.cache_data
def get_simulation_results(scenario_id: int, use_intel: bool):
    filepath = f"scenarios/scenario_{scenario_id}.json"
    if not os.path.exists(filepath):
        return None, None
        
    scenario = load_scenario(filepath)
    
    assign_plans(scenario, use_intelligent=use_intel)
    timelines = run_simulation(scenario)
    
    return scenario, timelines

scenario, timelines = get_simulation_results(selected_id, use_intelligent)

if scenario is None:
    st.error(f"Scenario file scenarios/scenario_{selected_id}.json not found.")
    st.stop()

st.markdown(f"""
    <div class="scenario-header">
        <div class="scenario-title">{scenario.name}</div>
        <div class="scenario-desc">{scenario.description}</div>
        <div style="margin-top: 0.5rem; font-size: 0.85rem; color: #64748B;">
            <b>Weights:</b> Individual: {scenario.weights.individual} | 
            Operator: {scenario.weights.operator} | 
            Overall: {scenario.weights.overall}
        </div>
    </div>
""", unsafe_allow_html=True)

tab_input, tab_bus, tab_station = st.tabs([
    "Scenario Input", 
    "Per-Bus Results", 
    "Per-Station Results"
])

base_time = scenario.world.base_time

# TAB 1: Scenario Input View
with tab_input:
    st.subheader("Buses Input Configuration", anchor=False)
    
    bus_data = []
    for bus in scenario.buses:
        bus_data.append({
            "Bus ID": bus.id,
            "Operator": bus.operator.upper(),
            "Direction": "Bengaluru ➔ Kochi" if bus.direction == "BK" else "Kochi ➔ Bengaluru",
            "Departure Time": minutes_to_time_str(bus.departure_time_min, base_time),
            "Priority Bus": "Yes" if bus.is_priority else "No"
        })
        
    df_buses = pd.DataFrame(bus_data)
    st.dataframe(df_buses, use_container_width=True, hide_index=True)
    
    st.subheader("Physical Route & World Parameters", anchor=False)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Battery Range", f"{scenario.world.battery_range_km} km")
    with col2:
        st.metric("Bus Speed", f"{scenario.world.speed_kmh} km/h")
    with col3:
        st.metric("Charge Duration", f"{scenario.world.charge_duration_min} mins")

# TAB 2: Per-Bus Timetable Results
with tab_bus:
    st.subheader("Bus Timetable Summary", anchor=False)
    
    per_bus_rows = []
    for bus in scenario.buses:
        timeline = timelines[bus.id]
        
        # Prepare stop data
        stop_cols = ["-"] * 4
        for i, stop in enumerate(bus.charging_stops):
            if i >= 4:
                break
            arr_str = minutes_to_time_str(stop.arrival_time_min, base_time)
            wait_str = f"{int(round(stop.wait_min))}m"
            start_str = minutes_to_time_str(stop.charge_start, base_time)
            end_str = minutes_to_time_str(stop.charge_end, base_time)
            
            stop_cols[i] = f"{stop.station_id} (arr: {arr_str}, wait: {wait_str}, start: {start_str}, end: {end_str})"
            
        final_arrival = minutes_to_time_str(timeline.destination_arrival_time_min, base_time) if timeline.destination_arrival_time_min is not None else "-"
        
        per_bus_rows.append({
            "Bus ID": bus.id,
            "Operator": bus.operator.upper(),
            "Direction": bus.direction,
            "Departure Time": minutes_to_time_str(bus.departure_time_min, base_time),
            "Stops Assigned": ", ".join(timeline.stops),
            "Stop 1 Details": stop_cols[0],
            "Stop 2 Details": stop_cols[1],
            "Stop 3 Details": stop_cols[2],
            "Stop 4 Details": stop_cols[3],
            "Final Arrival Time": final_arrival,
            "Total Wait Time (min)": timeline.total_wait_min
        })
        
    df_timetable = pd.DataFrame(per_bus_rows)
    st.dataframe(df_timetable, use_container_width=True, hide_index=True)

# TAB 3: Per-Station Queue Results
with tab_station:
    st.subheader("Station-Wise Charging Sequences", anchor=False)
    
    station_sessions = {s.id: [] for s in scenario.world.stations}
    
    for bus in scenario.buses:
        timeline = timelines[bus.id]
        for stop in bus.charging_stops:
            if stop.charge_start > 0 or stop.arrival_time_min >= 0:
                station_sessions[stop.station_id].append({
                    "Bus ID": bus.id,
                    "Operator": bus.operator.upper(),
                    "Arrival Time": stop.arrival_time_min,
                    "Charge Start": stop.charge_start,
                    "Charge End": stop.charge_end,
                    "Wait Time (min)": stop.wait_min
                })
                
    # Sort sessions by charge start time to represent queue execution order
    for sid in station_sessions:
        station_sessions[sid].sort(key=lambda x: (x["Charge Start"], x["Bus ID"]))
        
    for station in scenario.world.stations:
        st.markdown(f'<div class="station-card-title">{station.name} (Chargers: {station.chargers})</div>', unsafe_allow_html=True)
        sessions = station_sessions[station.id]
        
        # Split sessions by direction
        bk_sessions = [s for s in sessions if "BK" in s["Bus ID"]]
        kb_sessions = [s for s in sessions if "KB" in s["Bus ID"]]
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**Bengaluru ➔ Kochi (BK) Queue**")
            if not bk_sessions:
                st.info("No BK buses charged here.")
                st.dataframe(pd.DataFrame(columns=["Order", "Bus ID", "Operator", "Arrival Time", "Charge Start Time", "Charge End Time", "Wait Time (min)"]), use_container_width=True, hide_index=True)
            else:
                bk_rows = []
                for order, s in enumerate(bk_sessions, 1):
                    bk_rows.append({
                        "Order": f"{order}st" if order == 1 else f"{order}nd" if order == 2 else f"{order}rd" if order == 3 else f"{order}th",
                        "Bus ID": s["Bus ID"],
                        "Operator": s["Operator"],
                        "Arrival Time": minutes_to_time_str(s["Arrival Time"], base_time),
                        "Charge Start Time": minutes_to_time_str(s["Charge Start"], base_time),
                        "Charge End Time": minutes_to_time_str(s["Charge End"], base_time),
                        "Wait Time (min)": s["Wait Time (min)"]
                    })
                st.dataframe(pd.DataFrame(bk_rows), use_container_width=True, hide_index=True)
                
        with col2:
            st.markdown("**Kochi ➔ Bengaluru (KB) Queue**")
            if not kb_sessions:
                st.info("No KB buses charged here.")
                st.dataframe(pd.DataFrame(columns=["Order", "Bus ID", "Operator", "Arrival Time", "Charge Start Time", "Charge End Time", "Wait Time (min)"]), use_container_width=True, hide_index=True)
            else:
                kb_rows = []
                for order, s in enumerate(kb_sessions, 1):
                    kb_rows.append({
                        "Order": f"{order}st" if order == 1 else f"{order}nd" if order == 2 else f"{order}rd" if order == 3 else f"{order}th",
                        "Bus ID": s["Bus ID"],
                        "Operator": s["Operator"],
                        "Arrival Time": minutes_to_time_str(s["Arrival Time"], base_time),
                        "Charge Start Time": minutes_to_time_str(s["Charge Start"], base_time),
                        "Charge End Time": minutes_to_time_str(s["Charge End"], base_time),
                        "Wait Time (min)": s["Wait Time (min)"]
                    })
                st.dataframe(pd.DataFrame(kb_rows), use_container_width=True, hide_index=True)

