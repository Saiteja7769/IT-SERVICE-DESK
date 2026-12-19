"""SQLite database initialization, connection helper, and KPMG-aligned seed data."""
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from app.sla import compute_sla_due_at

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "itsm.db"


def get_db_path() -> Path:
    env_path = os.environ.get("ITSM_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(seed: bool = True) -> None:
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_number TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                impact TEXT NOT NULL DEFAULT 'Department',
                status TEXT NOT NULL DEFAULT 'Open',
                department TEXT NOT NULL,
                reporter_name TEXT NOT NULL,
                reporter_email TEXT NOT NULL,
                assigned_to TEXT,
                root_cause TEXT,
                resolution_notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                sla_due_at TEXT NOT NULL,
                resolved_at TEXT,
                closed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS incident_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL,
                author TEXT NOT NULL,
                role TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS incident_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
            CREATE INDEX IF NOT EXISTS idx_incidents_priority ON incidents(priority);
            CREATE INDEX IF NOT EXISTS idx_incidents_category ON incidents(category);
            CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at);
            """
        )
        conn.commit()

        if seed:
            count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
            if count == 0:
                _seed_data(conn)
    finally:
        conn.close()


def _seed_data(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc)

    # 30 realistic enterprise incidents spanning the past 28 days
    samples = [
        # (days_ago, hours_offset, title, desc, category, priority, impact, status, dept, reporter, email, assignee, resolve_hours, root_cause, res_notes)
        (27, 2, "VPN gateway timeout for APAC remote staff", "Multiple consultants unable to establish AnyConnect VPN tunnel to Singapore gateway.", "Network", "P1 - Critical", "Enterprise", "Closed", "Advisory", "Ananya Rao", "ananya.rao@enterprise.com", "Vikram Mehta", 3.2, "Expired RADIUS TLS certificate on primary gateway", "Renewed certificate and restarted tunnel daemon."),
        (26, 4, "SAP S/4HANA invoice posting error 500", "Finance team receiving HTTP 500 when posting vendor invoices in SAP portal.", "Software", "P2 - High", "Department", "Closed", "Finance", "Rohan Deshmukh", "rohan.d@enterprise.com", "Priya Nair", 6.5, "ABAP memory heap exhaustion on batch worker", "Increased heap quota and cleared stuck locks."),
        (25, 1, "Laptop BitLocker recovery loop after Windows patch", "Device prompts for 48-digit BitLocker key on every reboot post KB5034441.", "Hardware", "P3 - Medium", "Individual", "Closed", "Audit", "Meera Iyer", "meera.iyer@enterprise.com", "Arjun Kulkarni", 14.0, "TPM PCR7 measurement shift after BIOS update", "Suspended BitLocker, updated BIOS, and re-sealed TPM."),
        (24, 6, "MFA token sync failure for Okta SSO", "New joiners unable to enroll Okta Verify push notifications.", "Access & IAM", "P2 - High", "Department", "Resolved", "Human Resources", "Siddharth Joshi", "siddharth.j@enterprise.com", "Neha Kapoor", 5.8, "NTP clock drift on directory sync agent", "Synced NTP daemon and re-triggered Okta provisioning."),
        (23, 3, "Phishing simulation attachment bypass report", "Suspicious macro-enabled .xlsm reached Tax mailbox bypassing quarantine.", "Security", "P1 - Critical", "Enterprise", "Closed", "Tax", "Kavita Menon", "kavita.m@enterprise.com", "Vikram Mehta", 2.4, "Unlisted sender domain spoofed internal header", "Blocked sender domain, purged 14 mailboxes, updated DMARC rule."),
        (21, 5, "Azure DevOps pipeline agent offline", "CI/CD build agents stuck in queued state for Risk Analytics repo.", "Cloud & Infra", "P2 - High", "Department", "Closed", "Risk Consulting", "Devansh Verma", "devansh.v@enterprise.com", "Priya Nair", 7.1, "Disk space exhausted on self-hosted runner pool", "Cleaned Docker layer cache and enabled auto-pruning."),
        (20, 2, "Conference room AV Crestron panel unresponsive", "Boardroom 4B touch controller frozen before client steering committee.", "Hardware", "P2 - High", "Department", "Closed", "Operations", "Pooja Sharma", "pooja.s@enterprise.com", "Arjun Kulkarni", 2.0, "PoE switch port negotiation hang", "Power-cycled PoE port and updated Crestron firmware."),
        (18, 7, "Power BI Gateway scheduled refresh failure", "Executive SLA dataset failed 06:00 UTC refresh due to credential timeout.", "Software", "P3 - Medium", "Department", "Closed", "Deal Advisory", "Nikhil Bansal", "nikhil.b@enterprise.com", "Neha Kapoor", 18.5, "Service principal secret expired", "Rotated Azure AD app secret and updated Power BI gateway."),
        (17, 1, "Wi-Fi packet loss on 7th floor East Wing", "Teams audio drops and 18% packet loss near collaborative pods.", "Network", "P2 - High", "Department", "Closed", "Advisory", "Tanvi Shah", "tanvi.s@enterprise.com", "Vikram Mehta", 9.5, "Co-channel interference from rogue AP", "Disabled rogue SSID and re-balanced Cisco WLC channels."),
        (15, 4, "Oracle ERP read-only role missing for intern batch", "6 new analysts lack GL inquiry permissions for Q4 close.", "Access & IAM", "P3 - Medium", "Department", "Closed", "Finance", "Rohan Deshmukh", "rohan.d@enterprise.com", "Neha Kapoor", 11.2, "IAM role mapping omitted in onboarding template", "Added GL_INQUIRY_RO role to analyst group."),
        (14, 3, "macOS Sonoma CrowdStrike sensor high CPU", "Falcon sensor consuming 85% CPU during large Excel macro runs.", "Security", "P3 - Medium", "Individual", "Resolved", "Risk Consulting", "Aditya Roy", "aditya.roy@enterprise.com", "Vikram Mehta", 20.0, "Real-time scan conflict with local temp folder", "Applied approved exclusion policy for temp directory."),
        (13, 6, "AWS S3 bucket policy blocking audit log export", "Automated CloudTrail archival job returning AccessDenied 403.", "Cloud & Infra", "P2 - High", "Enterprise", "Closed", "IT & Security", "Karan Malhotra", "karan.m@enterprise.com", "Priya Nair", 4.5, "KMS key policy missing CloudTrail service principal", "Updated KMS key policy and verified archival delivery."),
        (12, 2, "Microsoft Teams calendar add-in missing in Outlook", "Cannot generate Teams meeting links from desktop Outlook.", "Software", "P4 - Low", "Individual", "Closed", "Human Resources", "Sneha Patel", "sneha.p@enterprise.com", "Arjun Kulkarni", 30.0, "COM add-in disabled after Outlook crash", "Re-enabled Teams Meeting Add-in via registry policy."),
        (11, 5, "Printer queue jammed on 4th floor Legal MFP", "Confidential print jobs stuck in spooler for 45 minutes.", "Hardware", "P4 - Low", "Department", "Closed", "Legal", "Varun Gupta", "varun.g@enterprise.com", "Arjun Kulkarni", 16.0, "Corrupted PostScript job blocking spooler", "Cleared print spooler cache and restarted print service."),
        (10, 1, "DNS resolution intermittent for internal GitLab", "Developers getting NXDOMAIN for git.internal.corp.", "Network", "P1 - Critical", "Enterprise", "Closed", "Technology", "Ishaan Verma", "ishaan.v@enterprise.com", "Vikram Mehta", 5.2, "Secondary DNS zone transfer failed after firewall change", "Fixed TCP/53 rule and forced zone transfer."),
        (9, 4, "Salesforce SSO SAML assertion invalid signature", "Sales ops locked out of CRM after IDP certificate rotation.", "Access & IAM", "P1 - Critical", "Enterprise", "Resolved", "Operations", "Pooja Sharma", "pooja.s@enterprise.com", "Neha Kapoor", 3.6, "Stale X.509 cert cached in Salesforce SSO settings", "Uploaded new IDP metadata XML and tested SAML login."),
        (8, 3, "Snowflake warehouse auto-suspend not triggering", "Compute credits spiking overnight due to idle BI queries.", "Cloud & Infra", "P3 - Medium", "Department", "Resolved", "Deal Advisory", "Nikhil Bansal", "nikhil.b@enterprise.com", "Priya Nair", 26.5, "Keep-alive ping from legacy Tableau workbook", "Set auto-suspend to 300s and notified workbook owner."),
        (7, 2, "USB-C docking station dual monitor flicker", "External 4K displays blank out every 10 minutes on ThinkPad X1.", "Hardware", "P4 - Low", "Individual", "Closed", "Audit", "Meera Iyer", "meera.iyer@enterprise.com", "Arjun Kulkarni", 42.0, "Outdated DisplayLink & Thunderbolt firmware", "Flashed dock firmware and updated Intel Iris driver."),
        (6, 5, "Suspicious impossible-travel alert for Partner account", "Login detected from Frankfurt and Mumbai within 12 minutes.", "Security", "P1 - Critical", "Individual", "Resolved", "Advisory", "Ananya Rao", "ananya.rao@enterprise.com", "Vikram Mehta", 1.8, "User connected via personal mobile hotspot + corporate VPN", "Verified with partner, revoked old tokens, documented exception."),
        (5, 3, "Python Anaconda license compliance warning", "Data science team seeing commercial repo block on workstation.", "Software", "P3 - Medium", "Department", "Resolved", "Risk Consulting", "Devansh Verma", "devansh.v@enterprise.com", "Priya Nair", 19.0, "Default conda channel pointing to restricted repo", "Configured .condarc to use internal Artifactory conda-forge mirror."),
        # Active / Open / In Progress / Pending incidents (some On Track, some At Risk, some Breached)
        (3, 1, "Core switch BGP flap in Mumbai DC", "Intermittent routing drops between Mumbai DC and AWS Direct Connect.", "Network", "P1 - Critical", "Enterprise", "In Progress", "Technology", "Ishaan Verma", "ishaan.v@enterprise.com", "Vikram Mehta", None, "Suspected SFP+ transceiver degradation on port Te1/0/24", None),
        (2, 6, "HRIS Workday payroll export timeout", "Monthly payroll batch timing out at 85% completion.", "Software", "P2 - High", "Department", "In Progress", "Human Resources", "Siddharth Joshi", "siddharth.j@enterprise.com", "Priya Nair", None, None, None),
        (2, 2, "Service account password rotation broke ETL", "Nightly SQL Server to Snowflake pipeline failing authentication.", "Access & IAM", "P2 - High", "Enterprise", "Open", "Deal Advisory", "Nikhil Bansal", "nikhil.b@enterprise.com", "Neha Kapoor", None, None, None),
        (1, 8, "Endpoint DLP blocking encrypted client zip", "Engagement team unable to upload audited financials to client portal.", "Security", "P2 - High", "Department", "Pending", "Audit", "Meera Iyer", "meera.iyer@enterprise.com", "Vikram Mehta", None, "DLP rule triggers false positive on password-protected archive", None),
        (1, 4, "Kubernetes ingress 502 Bad Gateway on UAT", "QA team unable to reach tax-calc microservice on UAT cluster.", "Cloud & Infra", "P3 - Medium", "Department", "In Progress", "Tax", "Kavita Menon", "kavita.m@enterprise.com", "Priya Nair", None, None, None),
        (0, 5, "New MacBook Pro MDM enrollment stalled", "JAMF profile stuck at 'Installing Security Policies' for 3 hours.", "Hardware", "P3 - Medium", "Individual", "Open", "Advisory", "Tanvi Shah", "tanvi.s@enterprise.com", "Arjun Kulkarni", None, None, None),
        (0, 3, "Zoom webinar breakout rooms audio echo", "All-hands rehearsal experiencing severe audio feedback.", "Software", "P3 - Medium", "Enterprise", "In Progress", "Operations", "Pooja Sharma", "pooja.s@enterprise.com", "Arjun Kulkarni", None, None, None),
        (0, 2, "Request: Elevated AWS sandbox IAM role", "Need temporary PowerUserAccess in sandbox-04 for PoC.", "Access & IAM", "P4 - Low", "Individual", "Open", "Risk Consulting", "Aditya Roy", "aditya.roy@enterprise.com", None, None, None, None),
        (0, 1, "Guest Wi-Fi captive portal SSL warning", "Visitors seeing certificate mismatch on KPMG-Guest SSID.", "Network", "P2 - High", "Department", "Open", "Operations", "Pooja Sharma", "pooja.s@enterprise.com", None, None, None, None),
        (0, 0, "Shared drive quota alert on Legal_Archive", "Network share at 96% capacity ahead of quarter-end.", "Cloud & Infra", "P4 - Low", "Department", "Pending", "Legal", "Varun Gupta", "varun.g@enterprise.com", "Priya Nair", None, None, None),
    ]

    for idx, item in enumerate(samples, start=1):
        (
            days_ago,
            hours_offset,
            title,
            desc,
            category,
            priority,
            impact,
            status,
            dept,
            reporter,
            email,
            assignee,
            resolve_hours,
            root_cause,
            res_notes,
        ) = item
        created_dt = now - timedelta(days=days_ago, hours=hours_offset)
        created_iso = created_dt.isoformat()
        sla_due_iso = compute_sla_due_at(created_iso, priority)

        resolved_iso = None
        closed_iso = None
        updated_dt = created_dt + timedelta(minutes=30)

        if resolve_hours is not None:
            resolved_dt = created_dt + timedelta(hours=resolve_hours)
            resolved_iso = resolved_dt.isoformat()
            updated_dt = resolved_dt
            if status == "Closed":
                closed_dt = resolved_dt + timedelta(hours=2)
                closed_iso = closed_dt.isoformat()
                updated_dt = closed_dt

        ticket_num = f"INC-2026-{idx:04d}"
        cur = conn.execute(
            """
            INSERT INTO incidents (
                ticket_number, title, description, category, priority, impact,
                status, department, reporter_name, reporter_email, assigned_to,
                root_cause, resolution_notes, created_at, updated_at,
                sla_due_at, resolved_at, closed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_num,
                title,
                desc,
                category,
                priority,
                impact,
                status,
                dept,
                reporter,
                email,
                assignee,
                root_cause,
                res_notes,
                created_iso,
                updated_dt.isoformat(),
                sla_due_iso,
                resolved_iso,
                closed_iso,
            ),
        )
        inc_id = cur.lastrowid

        conn.execute(
            """
            INSERT INTO incident_audit_log (incident_id, actor, action, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (inc_id, reporter, "CREATED", f"Incident {ticket_num} logged with priority {priority}.", created_iso),
        )

        if assignee:
            conn.execute(
                """
                INSERT INTO incident_comments (incident_id, author, role, body, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    inc_id,
                    assignee,
                    "IT Support",
                    f"Initial triage completed. Assigned to {assignee} for investigation.",
                    (created_dt + timedelta(minutes=25)).isoformat(),
                ),
            )
        if res_notes:
            conn.execute(
                """
                INSERT INTO incident_audit_log (incident_id, actor, action, details, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (inc_id, assignee or "IT Support", "RESOLVED", res_notes, resolved_iso),
            )

    conn.commit()
