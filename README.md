# CYBER ECHO

**An AI-Powered Behavioral Memory and Cybersecurity Investigation Platform**

CYBER ECHO is a defensive cybersecurity investigation platform that learns the normal behavioral patterns of users and machines, detects unusual deviations using Behavioral Memory + Isolation Forest Machine Learning, correlates related events over time using a NetworkX relationship graph, and generates explainable security alerts for SOC analysts.

> **Important Principle:** CYBER ECHO never claims that an anomaly automatically proves an attack. Every alert is presented as a contextual indicator requiring human analyst verification.

---

## 1. Problem Statement

Traditional security monitoring often evaluates individual events in isolation or relies on static signatures. However, several individually plausible events—such as a login, a resource query, a permission change, and a file download—can become suspicious when viewed together and compared against a user's historical baseline.

## 2. Proposed Solution

CYBER ECHO builds a persistent **Behavioral Memory** for each user and machine:
1. **Learns** normal working hours, typical machines, frequently accessed resources, event types, and daily activity volume.
2. **Detects** deviations using both configurable behavioral rules and an **Isolation Forest** anomaly detection model.
3. **Correlates** temporally proximate events into coherent behavioral sequences using **NetworkX**.
4. **Explains** every alert in plain English with supporting events, triggered rules, ML evidence, and recommended next steps.

---

## 3. Main Functionalities

- **Event Collection & Processing (`modules/ingestion/`)**: CSV & JSON ingestion, schema validation, timestamp normalization, deduplication, and public dataset adapters (`LANL`, `CIC-IDS2017`, `TON_IoT`).
- **Behavioral Memory Engine (`modules/memory/`)**: Per-user behavioral profiling with Learning, Monitoring, and Conservative Updating (EMA) modes, baseline freezing, fallback profiles for new users, and SQLite persistence.
- **Anomaly Detection & Correlation (`modules/detection/`, `modules/correlation/`)**: 13 engineered numerical features, Scikit-learn Isolation Forest, configurable behavioral deviation rules, NetworkX entity-event graph, and transparent 0–100 risk scoring.
- **Alerts & Investigation (`modules/alerts/`, `modules/explainability/`)**: Explainable sequence & standalone alerts, SQLite persistence, analyst status workflow (`New`, `Under investigation`, `Resolved`, `False positive`), and audit history.
- **FastAPI Backend (`backend/`)**: REST API with Pydantic validation, CORS support, server-side SQLite pagination, and dataset-source separation (`synthetic` vs `lanl` vs `custom`).
- **React + TypeScript SOC Dashboard (`frontend/`)**: 6-page dark-themed interface built with Vite, React, TypeScript, Tailwind CSS, Recharts, and React Flow. (Legacy Streamlit UI in `app.py` is preserved for backward compatibility.)

---

## 4. Architecture

```mermaid
flowchart LR
    A["CSV / JSON Logs & Synthetic Generator"] --> B["Ingestion & Validation (loader, validator, normalizer)"]
    B --> C["SQLite Persistence (events, profiles, alerts)"]
    B --> D["Behavioral Memory Engine (per-user baselines)"]
    D --> E["Feature Engineering (13 numerical features)"]
    E --> F["Isolation Forest ML Model"]
    D --> G["Behavioral Deviation Rules"]
    F --> H["Temporal Correlation & NetworkX Graph"]
    G --> H
    H --> I["Transparent Risk Scoring (0-100)"]
    I --> J["Explainable Alert Manager"]
    J --> C
    C --> K["FastAPI REST API (backend/)"]
    K --> L["React + TypeScript SOC Dashboard (frontend/)"]
```

---

## 5. Technologies Used

- **Backend & AI Engine:** Python 3.11+, FastAPI, Uvicorn, Pandas, NumPy, Scikit-learn (`IsolationForest`, `StandardScaler`), NetworkX, Joblib, SQLite (`sqlite3`)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Recharts, React Flow (`@xyflow/react`), Lucide Icons
- **Testing:** Pytest, HTTPX (`ASGITransport`)

---

## 6. Installation & Environment Setup (Windows PowerShell)

```powershell
# 1. Navigate to project root
cd c:\Users\hp\hackaton-CYBERECHO

# 2. Create & activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install Python backend dependencies
pip install -r requirements.txt

# 4. Install React frontend dependencies
cd frontend
npm install
cd ..
```

---

## 7. Dataset Generation, Model Training & Evaluation

```powershell
# Generate reproducible synthetic dataset (events + separate ground-truth labels)
python -m training.generate_data --days 10 --train-days 7 --seed 42

# Train Behavioral Profiles & Isolation Forest on baseline days only
python -m training.train_model

# Evaluate on held-out test split (no data leakage)
python -m training.evaluate_model
```

---

## 8. Running Tests

```powershell
pytest -v
```

---

## 9. Launching the Application (FastAPI + React)

Open two PowerShell terminals in `c:\Users\hp\hackaton-CYBERECHO`:

**Terminal 1 — Python FastAPI Backend (port 8000):**
```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — React + Vite Frontend (port 5173):**
```powershell
cd frontend
npm run dev
```

Then open **http://localhost:5173** in your browser:
1. Click **Load Demo & Run** in the sidebar (or go to **Data Management**) to run the synthetic scenario.
2. Use the **Dataset Scope** switcher in the top bar (`All Datasets`, `Synthetic Test Data`, `Real LANL Dataset`, `Custom Uploads`) to inspect real LANL dataset results separately from synthetic test data.
3. Explore **Overview**, **Behavioral Memory**, **Anomaly Detection**, **Cyber Echo Graph**, **Alerts & Investigation**, and **Data Management**.

---

## 10. Demo Scenario (Hackathon Walkthrough)

The built-in synthetic dataset simulates 5 distinct user personas over 10 days (7 days clean baseline + 3 days evaluation):
- **Primary Scenario (`SEQ-A` — `alice.chen`, Finance Analyst):**
  - Normally works 08:00–17:00 on `WS-FIN-01` accessing `erp_portal` and `budget_sheets`.
  - On Day 9 at **02:14 AM**, Alice logs in from an unfamiliar machine `WS-OPS-99`, queries `iam_policies`, performs a `permission_change` on `payroll_db`, and downloads `payroll_db` and `hr_records` in rapid succession.
  - CYBER ECHO flags each deviation, correlates the 6 events into a sequence, assigns a High/Critical risk indicator, and generates an explainable alert with investigation steps.

---

## 11. Real LANL Authentication Dataset (`lanl-auth-dataset-1-00.bz2`)

- **Official Source:** https://lanl.ma.ic.ac.uk/data/auth/
- **File Name:** `lanl-auth-dataset-1-00.bz2` (BZ2-compressed CSV)
- **Fields:** `time` (integer seconds offset), `user` (anonymized user ID), `computer` (anonymized computer ID)
- **Placement:** Place the downloaded file at `c:\Users\hp\hackaton-CYBERECHO\data\raw\lanl-auth-dataset-1-00.bz2` (no manual extraction required).

### CLI Streaming Ingestion, Training & Evaluation (Chronological Split)
```powershell
# Stream up to 50,000 records in 25,000-row chunks (70% baseline train / 30% held-out test)
.\.venv\Scripts\python.exe -m training.run_lanl --max-records 50000 --chunk-size 25000
```
Or in the React UI (**Data Management** page), click **Stream & Evaluate Local LANL BZ2** or upload `.bz2` directly.

### LANL & Public Dataset Limitations
- **No Confirmed Attack Labels:** The LANL authentication dataset (`time,user,computer`) does not include ground-truth attack labels; detected anomalies are behavioral indicators for human analyst verification, not confirmed attacks. Precision/Recall/F1 are only computed on the separate synthetic evaluation split (`python -m training.evaluate_model`).
- **Other Public Adapters:** Adapters are also included for **CIC-IDS2017** and **TON_IoT** CSVs (`modules/ingestion/adapters.py`).

---

## 12. Limitations & Future Improvements

- **Synthetic Evaluation Scope:** High precision/recall on synthetic data demonstrates pipeline correctness, not real-world enterprise efficacy.
- **Future Work:** Real-time streaming ingestion (Kafka/Syslog), Active Directory/LDAP role context enrichment, SHAP TreeExplainer integration for per-feature attribution, and multi-tenant role-based access control.
