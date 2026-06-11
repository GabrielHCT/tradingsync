from datetime import datetime
from src.db import get_conn


def update_service(service_name: str, status: str, last_error: str = ""):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    cur = conn.cursor()

    if status == "OK":
        cur.execute("""
            INSERT INTO service_status (service_name, status, last_run, last_success, last_error, heartbeat)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(service_name) DO UPDATE SET
                status = excluded.status,
                last_run = excluded.last_run,
                last_success = excluded.last_success,
                last_error = '',
                heartbeat = excluded.heartbeat
        """, (service_name, status, now, now, "", now))
    else:
        cur.execute("""
            INSERT INTO service_status (service_name, status, last_run, last_error, heartbeat)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(service_name) DO UPDATE SET
                status = excluded.status,
                last_run = excluded.last_run,
                last_error = excluded.last_error,
                heartbeat = excluded.heartbeat
        """, (service_name, status, now, last_error, now))

    conn.commit()
    conn.close()
