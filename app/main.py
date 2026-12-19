"""FastAPI application for IT Service Desk & Incident Analytics System."""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.analytics import (
    get_analytics_summary,
    get_incident_trends,
    load_incidents_dataframe,
)
from app.database import get_connection, init_db
from app.models import CommentCreate, IncidentCreate, IncidentUpdate
from app.sla import compute_sla_due_at, evaluate_sla

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(seed=True)
    yield


app = FastAPI(
    title="IT Service Desk & Incident Analytics API",
    description="KPMG-aligned IT Service Management (ITSM) & SLA Analytics Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _enrich_incident(row) -> dict:
    item = dict(row)
    sla = evaluate_sla(
        item["created_at"],
        item["sla_due_at"],
        item["status"],
        item["resolved_at"],
    )
    item.update(sla)
    return item


@app.get("/", include_in_schema=False)
def serve_frontend():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return {"message": "IT Service Desk API is running. Frontend not found."}
    return FileResponse(str(index_file))


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "IT Service Desk & Incident Analytics System",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/incidents")
def list_incidents(
    status: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    sla_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
):
    conn = get_connection()
    try:
        query = "SELECT * FROM incidents WHERE 1=1"
        params = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if priority:
            query += " AND priority = ?"
            params.append(priority)
        if category:
            query += " AND category = ?"
            params.append(category)
        if department:
            query += " AND department = ?"
            params.append(department)
        if search:
            query += " AND (ticket_number LIKE ? OR title LIKE ? OR description LIKE ? OR reporter_name LIKE ?)"
            like = f"%{search}%"
            params.extend([like, like, like, like])

        query += " ORDER BY created_at DESC"
        rows = conn.execute(query, params).fetchall()
        results = [_enrich_incident(r) for r in rows]

        if sla_status:
            results = [r for r in results if r["sla_status"] == sla_status]

        return {"count": len(results), "incidents": results}
    finally:
        conn.close()


@app.post("/api/incidents", status_code=201)
def create_incident(payload: IncidentCreate):
    now_iso = datetime.now(timezone.utc).isoformat()
    sla_due_iso = compute_sla_due_at(now_iso, payload.priority)

    conn = get_connection()
    try:
        max_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM incidents").fetchone()[0]
        ticket_number = f"INC-2026-{max_id + 1:04d}"

        cur = conn.execute(
            """
            INSERT INTO incidents (
                ticket_number, title, description, category, priority, impact,
                status, department, reporter_name, reporter_email,
                created_at, updated_at, sla_due_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'Open', ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_number,
                payload.title.strip(),
                payload.description.strip(),
                payload.category,
                payload.priority,
                payload.impact,
                payload.department.strip(),
                payload.reporter_name.strip(),
                payload.reporter_email.strip(),
                now_iso,
                now_iso,
                sla_due_iso,
            ),
        )
        inc_id = cur.lastrowid

        conn.execute(
            """
            INSERT INTO incident_audit_log (incident_id, actor, action, details, created_at)
            VALUES (?, ?, 'CREATED', ?, ?)
            """,
            (
                inc_id,
                payload.reporter_name.strip(),
                f"Incident {ticket_number} submitted with priority {payload.priority}.",
                now_iso,
            ),
        )
        conn.commit()

        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (inc_id,)).fetchone()
        return _enrich_incident(row)
    finally:
        conn.close()


@app.get("/api/incidents/{incident_id}")
def get_incident(incident_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Incident not found")

        comments = conn.execute(
            "SELECT * FROM incident_comments WHERE incident_id = ? ORDER BY created_at ASC",
            (incident_id,),
        ).fetchall()
        audit_log = conn.execute(
            "SELECT * FROM incident_audit_log WHERE incident_id = ? ORDER BY created_at DESC",
            (incident_id,),
        ).fetchall()

        data = _enrich_incident(row)
        data["comments"] = [dict(c) for c in comments]
        data["audit_log"] = [dict(a) for a in audit_log]
        return data
    finally:
        conn.close()


@app.patch("/api/incidents/{incident_id}")
def update_incident(incident_id: int, payload: IncidentUpdate):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Incident not found")

        now_iso = datetime.now(timezone.utc).isoformat()
        updates = []
        params = []
        changes = []

        if payload.status is not None and payload.status != existing["status"]:
            updates.append("status = ?")
            params.append(payload.status)
            changes.append(f"Status: {existing['status']} -> {payload.status}")

            if payload.status == "Resolved" and not existing["resolved_at"]:
                updates.append("resolved_at = ?")
                params.append(now_iso)
            elif payload.status == "Closed":
                if not existing["resolved_at"]:
                    updates.append("resolved_at = ?")
                    params.append(now_iso)
                if not existing["closed_at"]:
                    updates.append("closed_at = ?")
                    params.append(now_iso)

        if payload.priority is not None and payload.priority != existing["priority"]:
            updates.append("priority = ?")
            params.append(payload.priority)
            new_sla_due = compute_sla_due_at(existing["created_at"], payload.priority)
            updates.append("sla_due_at = ?")
            params.append(new_sla_due)
            changes.append(f"Priority: {existing['priority']} -> {payload.priority}")

        if payload.assigned_to is not None and payload.assigned_to != existing["assigned_to"]:
            updates.append("assigned_to = ?")
            params.append(payload.assigned_to.strip() or None)
            changes.append(f"Assigned to: {payload.assigned_to.strip() or 'Unassigned'}")

        if payload.root_cause is not None:
            updates.append("root_cause = ?")
            params.append(payload.root_cause.strip() or None)
            changes.append("Updated root cause analysis")

        if payload.resolution_notes is not None:
            updates.append("resolution_notes = ?")
            params.append(payload.resolution_notes.strip() or None)
            changes.append("Updated resolution notes")

        if not updates:
            return _enrich_incident(existing)

        updates.append("updated_at = ?")
        params.append(now_iso)
        params.append(incident_id)

        conn.execute(
            f"UPDATE incidents SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        conn.execute(
            """
            INSERT INTO incident_audit_log (incident_id, actor, action, details, created_at)
            VALUES (?, ?, 'UPDATED', ?, ?)
            """,
            (incident_id, payload.updated_by, "; ".join(changes), now_iso),
        )
        conn.commit()

        updated = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        return _enrich_incident(updated)
    finally:
        conn.close()


@app.delete("/api/incidents/{incident_id}")
def delete_incident(incident_id: int):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Incident not found")
        conn.execute("DELETE FROM incidents WHERE id = ?", (incident_id,))
        conn.commit()
        return {"deleted": True, "incident_id": incident_id}
    finally:
        conn.close()


@app.post("/api/incidents/{incident_id}/comments", status_code=201)
def add_comment(incident_id: int, payload: CommentCreate):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Incident not found")

        now_iso = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            """
            INSERT INTO incident_comments (incident_id, author, role, body, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (incident_id, payload.author.strip(), payload.role, payload.body.strip(), now_iso),
        )
        conn.execute(
            "UPDATE incidents SET updated_at = ? WHERE id = ?",
            (now_iso, incident_id),
        )
        conn.execute(
            """
            INSERT INTO incident_audit_log (incident_id, actor, action, details, created_at)
            VALUES (?, ?, 'COMMENTED', ?, ?)
            """,
            (incident_id, payload.author.strip(), f"{payload.role} added a work note.", now_iso),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM incident_comments WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.get("/api/analytics/summary")
def analytics_summary():
    return get_analytics_summary()


@app.get("/api/analytics/trends")
def analytics_trends(days: int = Query(default=30, ge=7, le=90)):
    return {"days": days, "trends": get_incident_trends(days=days)}


@app.get("/api/analytics/export/csv")
def export_powerbi_csv():
    df = load_incidents_dataframe()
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
    available_cols = [c for c in export_cols if c in df.columns]
    csv_buffer = StringIO()
    df[available_cols].to_csv(csv_buffer, index=False)
    csv_buffer.seek(0)
    return StreamingResponse(
        iter([csv_buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=itsm_incidents_powerbi.csv"},
    )
