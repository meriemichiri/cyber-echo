# CYBER ECHO — Machine Learning & Behavioral Memory Guide

This document explains how CYBER ECHO learns user behavior, engineers features, detects anomalies, correlates events, and computes transparent risk scores.

---

## 1. Behavioral Memory Engine

Each user has a `UserBehaviorProfile` stored in SQLite (`user_profiles` table):
- **Hour & Login Hour Distributions:** Probability of activity at each hour `0..23`.
- **Resource & Machine Frequencies:** Historical share of each accessed resource and workstation/server.
- **Event Type Frequencies & Transitions:** Common actions and typical action-to-action transitions.
- **Volume & Cadence:** Mean and standard deviation of daily event counts, plus median active inter-event gap.

### Lifecycle Modes
1. **Learning Period:** Observes baseline events until `min_learning_events` (15) and `min_learning_days` (3) are reached (`is_mature = True`).
2. **Monitoring Period:** Compares new events against learned profiles. If a user lacks sufficient history, CYBER ECHO falls back to a global aggregate profile and marks confidence as `Low (Insufficient History)`.
3. **Conservative Updating:** When `freeze_baseline` is `False`, legitimate new events blend into the profile using an Exponential Moving Average (`ema_alpha = 0.10`), preventing sudden anomalous bursts from immediately poisoning the baseline.

---

## 2. Feature Engineering (`modules/detection/features.py`)

Every event is converted into **13 numerical features** using only historical profile statistics and past rolling-window context (never future events or ground-truth labels):

| Feature | Meaning |
| :--- | :--- |
| `hour_sin`, `hour_cos` | Cyclical time-of-day encoding so 23:55 and 00:05 remain close. |
| `day_of_week`, `is_weekend` | Day index (0–6) and weekend indicator. |
| `minutes_since_prev_activity` | Minutes since the user's previous event (capped at 480). |
| `hour_frequency` | User's historical probability of acting at this hour. |
| `resource_frequency` | User's historical probability of accessing this resource. |
| `machine_frequency` | User's historical probability of using this machine. |
| `event_type_frequency` | User's historical probability of performing this event type. |
| `events_in_rolling_window` | Number of events by the same user in the preceding 60 minutes. |
| `is_sensitive_resource` | Binary flag for sensitive targets (e.g., `payroll_db`, `iam_policies`). |
| `is_sensitive_event_type` | Binary flag for high-impact actions (`permission_change`, `file_download`). |
| `behavioral_deviation_magnitude` | `1 - mean(hour_frequency, resource_frequency, machine_frequency)`. |

---

## 3. Isolation Forest Anomaly Detection

CYBER ECHO standardizes the 13 features with `StandardScaler` and trains Scikit-learn's `IsolationForest` (`n_estimators=200`, configurable `contamination=0.05`) strictly on the baseline training split.

- `decision_function(X)` produces a raw score (negative = anomalous, positive = normal).
- We map this smoothly to `[0, 1]` via `ml_score = 1 / (1 + exp(6 * raw_score))` so higher values consistently mean more anomalous.
- If fewer than 10 training samples are available, the detector gracefully falls back to `behavioral_deviation_magnitude` without crashing.

---

## 4. Temporal Correlation & NetworkX Graph

`modules/correlation/event_graph.py` builds a heterogeneous `networkx.Graph` with `user`, `machine`, `resource`, and `event` nodes, plus `TEMPORAL_NEXT` edges between consecutive events by the same user within `120` minutes.

`modules/correlation/correlation_engine.py` groups consecutive notable events per user within `120` minutes into `CorrelatedSequence` chains (e.g., `login -> resource_access -> permission_change -> file_download`) and computes a `correlation_score` in `[0, 1]` from sequence length, action diversity, and mean preliminary deviation.

---

## 5. Transparent Risk Scoring (0–100)

The composite risk indicator combines four normalized components:

$$\text{Risk Score} = 100 \times (0.35 \cdot S_{\text{rules}} + 0.30 \cdot S_{\text{ML}} + 0.20 \cdot S_{\text{corr}} + 0.15 \cdot S_{\text{severity}})$$

- **Low:** `0 – 34.9`
- **Medium:** `35 – 59.9`
- **High:** `60 – 79.9`
- **Critical:** `80 – 100`

This score is a **triage prioritization indicator**, not a calibrated probability of an attack.
