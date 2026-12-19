-- ============================================================================
-- IT Service Desk & Incident Analytics System - SQL Analytics Queries (SQLite)
-- ============================================================================

-- 1. Overall Incident Volume & Open Backlog Summary
SELECT
    COUNT(*) AS total_incidents,
    SUM(CASE WHEN status IN ('Open', 'In Progress', 'Pending') THEN 1 ELSE 0 END) AS open_backlog,
    SUM(CASE WHEN status IN ('Resolved', 'Closed') THEN 1 ELSE 0 END) AS resolved_or_closed,
    SUM(CASE WHEN priority = 'P1 - Critical' AND status NOT IN ('Resolved', 'Closed') THEN 1 ELSE 0 END) AS critical_open
FROM incidents;

-- 2. SLA Compliance & Mean Time to Resolve (MTTR in Hours) by Priority
SELECT
    priority,
    COUNT(*) AS total_tickets,
    SUM(CASE
        WHEN COALESCE(resolved_at, datetime('now')) <= sla_due_at THEN 1
        ELSE 0
    END) AS sla_met_count,
    SUM(CASE
        WHEN COALESCE(resolved_at, datetime('now')) > sla_due_at THEN 1
        ELSE 0
    END) AS sla_breached_count,
    ROUND(
        100.0 * SUM(CASE WHEN COALESCE(resolved_at, datetime('now')) <= sla_due_at THEN 1 ELSE 0 END) / COUNT(*),
        1
    ) AS sla_compliance_pct,
    ROUND(
        AVG(CASE
            WHEN resolved_at IS NOT NULL
            THEN (julianday(resolved_at) - julianday(created_at)) * 24.0
        END),
        2
    ) AS avg_mttr_hours
FROM incidents
GROUP BY priority
ORDER BY priority ASC;

-- 3. Incident Hotspots by Category and Department
SELECT
    category,
    department,
    COUNT(*) AS incident_count,
    SUM(CASE WHEN priority IN ('P1 - Critical', 'P2 - High') THEN 1 ELSE 0 END) AS high_severity_count
FROM incidents
GROUP BY category, department
ORDER BY incident_count DESC, high_severity_count DESC;

-- 4. Support Engineer Workload & Resolution Leaderboard
SELECT
    COALESCE(assigned_to, 'Unassigned') AS engineer,
    COUNT(*) AS total_assigned,
    SUM(CASE WHEN status NOT IN ('Resolved', 'Closed') THEN 1 ELSE 0 END) AS active_queue,
    SUM(CASE WHEN status IN ('Resolved', 'Closed') THEN 1 ELSE 0 END) AS completed_tickets,
    ROUND(
        AVG(CASE
            WHEN resolved_at IS NOT NULL
            THEN (julianday(resolved_at) - julianday(created_at)) * 24.0
        END),
        2
    ) AS avg_resolution_hours
FROM incidents
GROUP BY COALESCE(assigned_to, 'Unassigned')
ORDER BY total_assigned DESC;

-- 5. Open Backlog Aging Report (Hours Since Creation)
SELECT
    ticket_number,
    title,
    priority,
    status,
    COALESCE(assigned_to, 'Unassigned') AS assigned_to,
    ROUND((julianday('now') - julianday(created_at)) * 24.0, 1) AS age_hours,
    sla_due_at
FROM incidents
WHERE status NOT IN ('Resolved', 'Closed')
ORDER BY age_hours DESC;
