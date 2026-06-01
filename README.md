# Bus Charging Scheduler

A discrete-event scheduling simulation tool for electric buses traveling the 540 km route between Bengaluru and Kochi. The system resolves contention at the 4 intermediate charging stations (A, B, C, D) using a weighted priority score algorithm.

## How to Run Locally

1. **Install Dependencies**:
   Ensure you have Python (version 3.9 or higher) installed. Run:
   ```bash
   pip install -r requirements.txt
   ```

2. **Start the Streamlit Server**:
   ```bash
   streamlit run app.py
   ```
   This will automatically launch the web interface in your browser (usually at `http://localhost:8501`).

## How to Configure Weights

Weights are parsed dynamically from each scenario's JSON file. To adjust the weights for any scenario:
1. Open the target scenario file (e.g., `scenarios/scenario_4.json`).
2. Locate the `"weights"` block:
   ```json
   "weights": {
     "individual": 1.0,
     "operator": 2.0,
     "overall": 1.0
   }
   ```
3. Modify the desired coefficient and save the file.
4. Refresh or re-run the Streamlit application. The scheduler will pick up the changes instantly without code updates.


## How to Add a New Scheduling Rule

Adding a new rule requires only editing **one** term in `scheduler/cost.py` and adding a weight config key to the JSON files.

### Step-by-Step Example: Implementing a Priority Bus Rule

Suppose we want buses with `is_priority = true` to jump the charging queue.

1. **Update Scenario JSON**:
   In your scenario JSON files, add a weight for the new priority rule:
   ```json
   "weights": {
     "individual": 1.0,
     "operator": 1.0,
     "overall": 1.0,
     "priority": 5.0
   }
   ```

2. **Update cost.py**:
   Open `scheduler/cost.py`. Update the `compute_priority_score` function to calculate the new rule component:
   ```python
   # 1. Fetch weight and define the priority value
   priority_val = 1.0 if getattr(bus, 'is_priority', False) else 0.0
   w_priority = getattr(weights, 'priority', 0.0)

   # 2. Add the term to the total score calculation
   total_score = (
       (weights.individual * individual_score) +
       (weights.operator * operator_score) +
       (weights.overall * overall_score) +
       (w_priority * priority_val)  # <-- Added one new term
   )
   ```

No modifications are needed in the core simulation engine or loaders.

## How to Add a New Scenario

1. **Create the Data File**:
   Create a new JSON file inside the `scenarios/` directory (e.g., `scenarios/scenario_6.json`) following the structure of `scenario_1.json`.

2. **Register in app.py**:
   Open `app.py`, locate the `scenario_options` dict, and add the new file entry:
   ```python
   scenario_options = {
       1: "Scenario 1: Even Spacing (Baseline)",
       # ...
       6: "Scenario 6: My Custom Scenario"
   }
   ```
