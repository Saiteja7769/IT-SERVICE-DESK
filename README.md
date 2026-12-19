# Project 01: IT Service Desk & Incident Analytics System

A KPMG-aligned, full-stack IT Service Management (ITSM) and SLA Analytics web application built with **Python**, **FastAPI**, **SQLite**, **HTML/CSS/JavaScript**, **Pandas**, **SQL**, **Postman**, and **Power BI**.

## Features
- **Employee Issue Portal:** Submit technical incidents with category, priority (`P1`–`P4`), business impact, and automatic ITIL SLA target calculation (`4h / 8h / 24h / 72h`).
- **IT Support Workbench:** Search and filter incidents by status, priority, category, or SLA state (`On Track`, `At Risk`, `Breached`, `Met`). Open the investigation drawer to assign engineers, update status, document root cause & resolution notes, add work notes, and inspect the audit trail.
- **Analytics & SLA Dashboard:** Real-time KPIs (Total Incidents, Open Backlog, SLA Compliance %, Mean Time to Resolve), 30-day Created vs. Resolved trend chart, category distribution, SLA performance by priority, and engineer workload table.
- **Data Analysis & Power BI Integration:** Standalone Pandas analytics script (`scripts/incident_analysis_pandas.py`), SQL reporting queries (`sql/analytics_queries.sql`), one-click `/api/analytics/export/csv` endpoint, and a Power BI DAX setup guide (`powerbi/PowerBI_Dashboard_Guide.md`).
- **API Testing:** Ready-to-import Postman v2.1 collection (`postman/IT_Service_Desk_API.postman_collection.json`) and automated `unittest` + `TestClient` suite (`tests/test_api.py`).

## Project Structure
```text
it-service-desk/
├── app/
│   ├── main.py          # FastAPI REST API + static frontend server
│   ├── database.py      # SQLite schema, connection & 30-ticket seed data
│   ├── models.py        # Pydantic v2 validation schemas
│   ├── sla.py           # ITIL SLA target & breach evaluation engine
│   └── analytics.py     # Pandas KPI, trend & Power BI export logic
├── static/
│   ├── index.html       # Web UI (Dashboard, Workbench, Employee Portal)
│   ├── styles.css       # KPMG-inspired responsive enterprise styling
│   └── app.js           # Interactive frontend controller & SVG charts
├── sql/
│   └── analytics_queries.sql
├── scripts/
│   └── incident_analysis_pandas.py
├── postman/
│   └── IT_Service_Desk_API.postman_collection.json
├── powerbi/
│   ├── PowerBI_Dashboard_Guide.md
│   ├── incidents_powerbi_dataset.csv
│   └── sla_summary_powerbi.csv
├── tests/
│   └── test_api.py
├── requirements.txt
└── README.md
```

## Quick Start
1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
2. **Run the FastAPI server**
   ```bash
   uvicorn app.main:app --reload
   ```
   Open `http://127.0.0.1:8000` for the web app, or `http://127.0.0.1:8000/docs` for interactive Swagger API docs.
3. **Run Pandas analytics & generate Power BI CSVs**
   ```bash
   python3 scripts/incident_analysis_pandas.py
   ```
4. **Run automated tests**
   ```bash
   python3 -m unittest discover -s tests -v
   ```

## Git & GitHub Workflow
```bash
git init
git add .
git commit -m "feat: initial IT Service Desk & Incident Analytics System"
```
