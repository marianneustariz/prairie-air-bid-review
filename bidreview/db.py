"""The database: the class MySQL database in the cloud. There is no local database file.

Connection settings (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME) come from .env (workflow scripts) or
.streamlit/secrets.toml (dashboard, and the Streamlit Cloud app's Secrets). Neither file is ever committed.
"""
import os
from pathlib import Path

from sqlalchemy import URL, create_engine, text

ROOT = Path(__file__).resolve().parents[1]

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS runs (run_id VARCHAR(60) PRIMARY KEY, event_id VARCHAR(40), started_at VARCHAR(30),
       finished_at VARCHAR(30), status VARCHAR(30), review_rounds INTEGER, open_flags INTEGER, benchmark_source VARCHAR(120),
       data_date VARCHAR(20), log_path VARCHAR(255), minutes_taken DOUBLE PRECISION)""",
    """CREATE TABLE IF NOT EXISTS events (event_id VARCHAR(40) PRIMARY KEY, title VARCHAR(255), category VARCHAR(80),
       issued VARCHAR(20), bids_due VARCHAR(20), required_by VARCHAR(20), lead_time_limit_days INTEGER, required_certs TEXT, items TEXT)""",
    """CREATE TABLE IF NOT EXISTS suppliers (supplier_id VARCHAR(10) PRIMARY KEY, supplier_name VARCHAR(120),
       orders_last_3_years INTEGER, on_time_rate DOUBLE PRECISION, last_late_delivery VARCHAR(20))""",
    """CREATE TABLE IF NOT EXISTS bids (run_id VARCHAR(60), bid_id VARCHAR(60), event_id VARCHAR(40), supplier_id VARCHAR(10),
       source_file VARCHAR(120), file_format VARCHAR(10), currency VARCHAR(5), lead_time_days INTEGER, valid_until VARCHAR(20), certs TEXT,
       row_id BIGINT AUTO_INCREMENT PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS bid_lines (run_id VARCHAR(60), bid_id VARCHAR(60), item_code VARCHAR(30), qty DOUBLE PRECISION,
       quoted_unit VARCHAR(40), pack_size INTEGER, quoted_price DOUBLE PRECISION, unit_price_usd DOUBLE PRECISION,
       line_cost_usd DOUBLE PRECISION, source_ref TEXT,
       row_id BIGINT AUTO_INCREMENT PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS fees (run_id VARCHAR(60), bid_id VARCHAR(60), description TEXT, amount_usd DOUBLE PRECISION,
       row_id BIGINT AUTO_INCREMENT PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS benchmarks (run_id VARCHAR(60), item_code VARCHAR(30), low_usd DOUBLE PRECISION,
       median_usd DOUBLE PRECISION, high_usd DOUBLE PRECISION, source TEXT,
       row_id BIGINT AUTO_INCREMENT PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS scores (run_id VARCHAR(60), bid_id VARCHAR(60), supplier_id VARCHAR(10), supplier_name VARCHAR(120),
       source_file VARCHAR(120), goods_usd DOUBLE PRECISION, fees_usd DOUBLE PRECISION, landed_cost_usd DOUBLE PRECISION,
       lead_time_days INTEGER, on_time_rate DOUBLE PRECISION, certs_provided INTEGER, certs_required INTEGER,
       blocking_flags INTEGER, warning_flags INTEGER, price_score DOUBLE PRECISION, delivery_score DOUBLE PRECISION,
       risk_score DOUBLE PRECISION, compliance_score DOUBLE PRECISION, total_score DOUBLE PRECISION,
       ready_to_award INTEGER, rank_no INTEGER,
       row_id BIGINT AUTO_INCREMENT PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS flags (run_id VARCHAR(60), bid_id VARCHAR(60), supplier_id VARCHAR(10), code VARCHAR(40),
       severity VARCHAR(10), message TEXT, evidence TEXT, fix_by VARCHAR(10), raised_by VARCHAR(40), review_round INTEGER,
       row_id BIGINT AUTO_INCREMENT PRIMARY KEY)""",
]
RUN_TABLES = ["bids", "bid_lines", "fees", "benchmarks", "scores", "flags", "runs"]


def _settings():
    keys = ["DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME"]
    vals = {k: os.environ.get(k, "") for k in keys}
    if not vals["DB_HOST"]:
        try:  # inside Streamlit
            import streamlit as st
            vals = {k: str(st.secrets.get(k, "")) for k in keys}
        except Exception:
            pass
    if not vals["DB_HOST"]:
        env = ROOT / ".env"
        if env.exists():
            for line in env.read_text().splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    if k.strip() in keys:
                        vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


class NotConfigured(RuntimeError):
    pass


def get_engine():
    s = _settings()
    missing = [k for k in ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME") if not s[k]]
    if missing:
        raise NotConfigured(f"Database login missing ({', '.join(missing)}). Copy .env.example to .env "
                            "(and .streamlit/secrets.toml.example to .streamlit/secrets.toml) and type in the five values from the instructor's email.")
    # URL.create handles any special characters in the password safely.
    url = URL.create("mysql+pymysql", username=s["DB_USER"], password=s["DB_PASSWORD"], host=s["DB_HOST"],
                     port=int(s["DB_PORT"] or 3306), database=s["DB_NAME"])
    # Optional: if the server requires an encrypted connection, put the path of its CA certificate in DB_SSL_CA
    # (.env / secrets.toml); the certificate is then verified.
    ca = os.environ.get("DB_SSL_CA") or s.get("DB_SSL_CA", "")
    connect_args = {"ssl": {"ca": ca}} if ca else {}
    # Few connections: the class server is shared by two courses.
    return create_engine(url, connect_args=connect_args, pool_size=2, max_overflow=0, pool_recycle=280, pool_pre_ping=True)


def describe(engine):
    return f"MySQL database {engine.url.database}"


def init_schema(engine):
    with engine.begin() as c:
        for stmt in SCHEMA:
            c.execute(text(stmt))
