import csv
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()

STATIONS = {
    "30098": {"name": "Dangan", "p50": 0.35, "p90": 0.65, "p95": 0.78, "max_rec": 1.15},
    "30096": {"name": "Quincentennial Bridge", "p50": 0.55, "p90": 0.78, "p95": 0.90, "max_rec": 1.25},
    "30099": {"name": "Barrage Upstream", "p50": 0.25, "p90": 0.50, "p95": 0.62, "max_rec": 0.95},
    "30097": {"name": "Barrage Downstream", "p50": 0.60, "p90": 1.10, "p95": 1.35, "max_rec": 2.10},
}

DS_GATE_SPIKE_CM_HR = 8.0   # Alert if Barrage D/S rises >= 8.0 cm/hr while U/S holds steady/drops
DAILY_REPORT_HOUR_UTC = 7

def build_csv_url(station_id):
    return "https://waterlevel.ie" + "/data/day/" + f"{station_id}_0001.csv"

def fetch_series(station_id):
    url = build_csv_url(station_id)
    req = urllib.request.Request(url, headers={"User-Agent": "CorribRowingMonitor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            lines = resp.read().decode("utf-8").splitlines()
    except urllib.error.HTTPError as e:
        print(f"Warning: {url} returned HTTP {e.code}")
        return []
    rows = []
    for row in csv.reader(lines):
        if len(row) >= 2 and row[0][:4].isdigit():
            try:
                rows.append((row[0], float(row[1])))
            except ValueError:
                continue
    return rows

def classify_level(val, cfg):
    if val >= cfg["max_rec"]:
        return "AT/ABOVE RECORD MAX"
    if val >= cfg["p95"]:
        return "VERY HIGH (>95%)"
    if val >= cfg["p90"]:
        return "HIGH (>90%)"
    if val >= cfg["p50"]:
        return "ABOVE NORMAL (50-90%)"
    return "NORMAL (<50%)"

def severity_rank(val, cfg):
    if val >= cfg["max_rec"]:
        return 3
    if val >= cfg["p95"]:
        return 2
    if val >= cfg["p90"]:
        return 1
    return 0

def estimate_flow_m3s(quin_level_m):
    if quin_level_m <= 0.15:
        return 15.0
    return round(165.0 * ((quin_level_m - 0.10) ** 1.65), 1)

def classify_flow(flow_m3s):
    if flow_m3s >= 208.0:
        return "EXTREME / RECORD FLOOD"
    if flow_m3s >= 114.0:
        return "VERY HIGH / FLOOD FLOW (>95%)"
    if flow_m3s >= 87.0:
        return "HIGH FLOW (>90%)"
    if flow_m3s >= 75.0:
        return "HEAVY STREAM (80-90%)"
    if flow_m3s >= 62.0:
        return "FRESH / STRONG STREAM (70-80%)"
    if flow_m3s >= 45.0:
        return "MODERATE STREAM (50-70%)"
    return "NORMAL / LIGHT STREAM (<50%)"

def send_ntfy(title, message, priority="default"):
    if not NTFY_TOPIC:
        raise ValueError("NTFY_TOPIC secret is empty or missing in GitHub Secrets.")
    url = "https://ntfy.sh" + "/" + NTFY_TOPIC
    req = urllib.request.Request(
        url,
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": priority, "Tags": "rowboat,ocean"},
        method="POST",
    )
    urllib.request.urlopen(req, timeout=15)

def main():
    report_lines = []
    alerts = []
    latest_vals = {}
    deltas_hr = {}
    prev_deltas_hr = {}

    for sid, cfg in STATIONS.items():
        series = fetch_series(sid)
        if len(series) < 6:
            report_lines.append(f"• {cfg['name']}: No recent data")
            continue

        _, val_now = series[-1]
        _, val_prev = series[-2]      # 15 mins ago
        _, val_1hr_ago = series[-5]   # 60 mins ago (4 x 15-min intervals)
        _, val_75m_ago = series[-6]   # 75 mins ago (for previous 1-hr window)

        delta_cm_hr = round((val_now - val_1hr_ago) * 100, 1)
        prev_delta_cm_hr = round((val_prev - val_75m_ago) * 100, 1)

        latest_vals[sid] = val_now
        deltas_hr[sid] = delta_cm_hr
        prev_deltas_hr[sid] = prev_delta_cm_hr
        band = classify_level(val_now, cfg)

        sign = "+" if delta_cm_hr >= 0 else ""
        report_lines.append(
            f"• {cfg['name']}: {val_now:.3f}m ({sign}{delta_cm_hr}cm/hr) — {band}"
        )

        # Alert ONLY when crossing upward into p90, p95, or record max
        if sid in ("30098", "30096", "30099"):
            if severity_rank(val_now, cfg) > severity_rank(val_prev, cfg):
                alerts.append(f"{cfg['name']} crossed into {band} ({val_now:.3f}m)")

    # Detect new Barrage gate opening (alert once when 1-hr spike first crosses threshold)
    ds_jump = deltas_hr.get("30097", 0.0)
    prev_ds_jump = prev_deltas_hr.get("30097", 0.0)
    us_delta = deltas_hr.get("30099", 0.0)

    if ds_jump >= DS_GATE_SPIKE_CM_HR and prev_ds_jump < DS_GATE_SPIKE_CM_HR and us_delta <= 1.5:
        alerts.append(
            f"Probable Barrage gate opening: D/S +{ds_jump}cm/hr (U/S {us_delta:+.1f}cm/hr)"
        )

    est_flow = estimate_flow_m3s(latest_vals.get("30096", 0.55))
    flow_band = classify_flow(est_flow)
    report_lines.append(f"\nEst. River Flow: ~{est_flow} m³/s — {flow_band}")

    now_utc = datetime.now(timezone.utc)
    is_morning_brief = (now_utc.hour == DAILY_REPORT_HOUR_UTC and now_utc.minute < 15)
    is_manual_test = (os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch")

    if alerts:
        title = "Corrib Flow / Gate Alert"
        body = "ALERTS:\n" + "\n".join(f"⚠️ {a}" for a in alerts) + "\n\nCURRENT LEVELS:\n" + "\n".join(report_lines)
        send_ntfy(title, body, priority="high")
    elif is_morning_brief or is_manual_test:
        title = "Corrib Rowing Report"
        body = "\n".join(report_lines)
        send_ntfy(title, body, priority="default")

if __name__ == "__main__":
    main()
