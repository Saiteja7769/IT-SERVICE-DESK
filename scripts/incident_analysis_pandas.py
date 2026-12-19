"""Standalone Pandas Incident & SLA Analytics Script + Power BI CSV Exporter."""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
from app.database import init_db
from app.analytics import load_incidents_dataframe, get_analytics_summary


def main() -> None:
    init_db(seed=True)
    df = load_incidents_dataframe()
    summary = get_analytics_summary()

    print("=== KPMG-Aligned IT Service Desk Analytics Report ===")
    print(f"Total Incidents : {summary['total_incidents']}")
    print(f"Open Backlog    : {summary['open_incidents']}")
    print(f"SLA Compliance  : {summary['sla_compliance_pct']}%")
    print(f"Overall MTTR    : {summary['mttr_hours']} hours")
    print(f"Breached / Risk : {summary['breached_count']} breached, {summary['at_risk_count']} at risk\n")

    print("--- SLA Performance by Priority ---")
    sla_df = pd.DataFrame(summary["sla_by_priority"])
    print(sla_df.to_string(index=False))

    out_dir = ROOT_DIR / "powerbi"
    out_dir.mkdir(parents=True, exist_ok=True)

    incidents_csv = out_dir / "incidents_powerbi_dataset.csv"
    sla_csv = out_dir / "sla_summary_powerbi.csv"

    export_cols = [
        "id",
        "ticket_number",
        "title",
        "category",
        "priority",
        "impact",
        "status",
        "department",
        "reporter_name",
        "assigned_to",
        "created_at",
        "created_date",
        "sla_due_at",
        "resolved_at",
        "closed_at",
        "sla_status",
        "is_sla_breached",
        "resolution_hours",
        "remaining_hours",
        "root_cause",
    ]
    df[export_cols].to_csv(incidents_csv, index=False)
    sla_df.to_csv(sla_csv, index=False)
    print(f"\nExported Power BI datasets:\n  - {incidents_csv}\n  - {sla_csv}")


if __name__ == "__main__":
    main()
