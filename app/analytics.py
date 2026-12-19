"""Pandas-powered analytics and Power BI export helpers."""
from datetime import datetime, timezone
import pandas as pd
from app.database import get_connection
from app.sla import evaluate_sla


def load_incidents_dataframe() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT * FROM incidents ORDER BY created_at DESC", conn)
    finally:
        conn.close()

    if df.empty:
        return df

    now = datetime.now(timezone.utc)
    sla_evals = df.apply(
        lambda row: evaluate_sla(
            row["created_at"],
            row["sla_due_at"],
            row["status"],
            row["resolved_at"],
            now=now,
        ),
        axis=1,
    )
    sla_df = pd.DataFrame(sla_evals.tolist(), index=df.index)
    df = pd.concat([df, sla_df], axis=1)
    df["created_dt"] = pd.to_datetime(df["created_at"], utc=True)
    df["created_date"] = df["created_dt"].dt.strftime("%Y-%m-%d")
    return df


def get_analytics_summary() -> dict:
    df = load_incidents_dataframe()
    if df.empty:
        return {
            "total_incidents": 0,
            "open_incidents": 0,
            "resolved_incidents": 0,
            "sla_compliance_pct": 100.0,
            "mttr_hours": 0.0,
            "breached_count": 0,
            "at_risk_count": 0,
            "critical_open_count": 0,
            "by_category": [],
            "by_priority": [],
            "by_status": [],
            "by_department": [],
            "sla_by_priority": [],
            "engineer_workload": [],
        }

    total = int(len(df))
    closed_mask = df["status"].isin(["Resolved", "Closed"])
    open_count = int((~closed_mask).sum())
    resolved_count = int(closed_mask.sum())

    breached_count = int(df["is_sla_breached"].sum())
    at_risk_count = int((df["sla_status"] == "At Risk").sum())
    sla_compliance = round(((total - breached_count) / total) * 100.0, 1)

    resolved_hours = df.loc[closed_mask & df["resolution_hours"].notna(), "resolution_hours"]
    mttr = round(float(resolved_hours.mean()), 2) if not resolved_hours.empty else 0.0

    critical_open = int(((~closed_mask) & (df["priority"] == "P1 - Critical")).sum())

    by_category = [
        {"label": str(k), "count": int(v)}
        for k, v in df["category"].value_counts().items()
    ]
    by_priority = [
        {"label": str(k), "count": int(v)}
        for k, v in df["priority"].value_counts().sort_index().items()
    ]
    by_status = [
        {"label": str(k), "count": int(v)}
        for k, v in df["status"].value_counts().items()
    ]
    by_department = [
        {"label": str(k), "count": int(v)}
        for k, v in df["department"].value_counts().head(8).items()
    ]

    sla_by_priority = []
    for prio, grp in df.groupby("priority"):
        p_total = int(len(grp))
        p_breached = int(grp["is_sla_breached"].sum())
        p_met = p_total - p_breached
        p_mttr = grp.loc[grp["resolution_hours"].notna(), "resolution_hours"].mean()
        sla_by_priority.append(
            {
                "priority": str(prio),
                "total": p_total,
                "met": p_met,
                "breached": p_breached,
                "compliance_pct": round((p_met / p_total) * 100.0, 1),
                "avg_resolution_hours": round(float(p_mttr), 2) if pd.notna(p_mttr) else None,
            }
        )
    sla_by_priority.sort(key=lambda x: x["priority"])

    assigned_df = df.copy()
    assigned_df["assigned_to"] = assigned_df["assigned_to"].fillna("Unassigned")
    engineer_workload = []
    for eng, grp in assigned_df.groupby("assigned_to"):
        e_open = int((~grp["status"].isin(["Resolved", "Closed"])).sum())
        e_resolved = int(grp["status"].isin(["Resolved", "Closed"]).sum())
        e_breached = int(grp["is_sla_breached"].sum())
        e_mttr = grp.loc[grp["resolution_hours"].notna(), "resolution_hours"].mean()
        engineer_workload.append(
            {
                "engineer": str(eng),
                "total": int(len(grp)),
                "open": e_open,
                "resolved": e_resolved,
                "breached": e_breached,
                "avg_resolution_hours": round(float(e_mttr), 2) if pd.notna(e_mttr) else None,
            }
        )
    engineer_workload.sort(key=lambda x: x["total"], reverse=True)

    return {
        "total_incidents": total,
        "open_incidents": open_count,
        "resolved_incidents": resolved_count,
        "sla_compliance_pct": sla_compliance,
        "mttr_hours": mttr,
        "breached_count": breached_count,
        "at_risk_count": at_risk_count,
        "critical_open_count": critical_open,
        "by_category": by_category,
        "by_priority": by_priority,
        "by_status": by_status,
        "by_department": by_department,
        "sla_by_priority": sla_by_priority,
        "engineer_workload": engineer_workload,
    }


def get_incident_trends(days: int = 30) -> list[dict]:
    df = load_incidents_dataframe()
    if df.empty:
        return []

    created_counts = df.groupby("created_date").size().rename("created")
    resolved_df = df[df["resolved_at"].notna()].copy()
    if not resolved_df.empty:
        resolved_df["resolved_date"] = pd.to_datetime(
            resolved_df["resolved_at"], utc=True
        ).dt.strftime("%Y-%m-%d")
        resolved_counts = resolved_df.groupby("resolved_date").size().rename("resolved")
    else:
        resolved_counts = pd.Series(dtype=int, name="resolved")

    all_dates = sorted(set(created_counts.index).union(set(resolved_counts.index)))
    all_dates = all_dates[-days:]

    return [
        {
            "date": d,
            "created": int(created_counts.get(d, 0)),
            "resolved": int(resolved_counts.get(d, 0)),
        }
        for d in all_dates
    ]
