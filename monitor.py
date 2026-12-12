import csv
import os
import urllib.request
from datetime import datetime, timezone

# 1. Reads your secret from GitHub Actions (Settings -> Secrets -> Actions -> NTFY_TOPIC)
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "your-secret-corrib-topic")

# 2. OPW Station definitions & Hydro-Data reference benchmarks (meters)
# Update p50 (Normal), p90 (High), p95, and max_rec from waterlevel.ie/hydro-data/
STATIONS = {
    "30098": {
        "name": "Dangan",
        "csv": "https://waterlevel.ie",
        "p50": 0.35, "p90": 0.65, "p95": 0.78, "max_rec": 1.15,
    },
    "30096": {
        "name": "Quincentennial Bridge",
        "csv": "https://waterlevel.ie",
        "p50": 0.55, "p90": 0.78, "p95": 0.90, "max_rec": 1.25,
    },
    "30099": {
        "name": "Barrage Upstream",
        "csv": "https://waterlevel.ie",
        "p50": 0.25, "p90": 0.50, "p95": 0.62, "max_rec": 0.95,
    },
    "30097": {
        "name": "Barrage Downstream",
        "csv": "https://waterlevel.ie",
        "p50": 0.60, "p90": 1.10, "p95": 1.35, "max_rec": 2.10,
    },
}

# Alert & schedule settings
DS_GATE_SPIKE_CM = 6.0      # Alert if Barrage D/S jumps >= 6 cm in 30 mins
DAILY_REPORT_HOUR_UTC = 7   # Daily morning summary around 07:00 UTC (7am winter / 8am summer)


def fetch_series(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CorribRowingMonitor/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        lines = resp.read().decode("utf-8").splitlines()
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


def estimate_flow_m3s(quin_level_m):
    """
    Approximate Corrib discharge (m3/s) from Quincentennial Bridge stage.
    Calibrate coefficients against OPW Hydro-Data rating curve for Station 30061/30096.
    """
    if quin_level_m <= 0.15:
        return 15.0
    return round(165.0 * ((quin_level_m - 0.10) ** 1.65), 1)


def send_ntfy(title, message, priority="default"):
    url = f"https://ntfy.sh{NTFY_TOPIC.strip()}"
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
    deltas_30m = {}

    for sid, cfg in STATIONS.items():
        series = fetch_series(cfg["csv"])
        if len(series) < 3:
            continue

        ts_now, val_now = series[-1]
        _, val_30m_ago = series[-3]  # 15-min intervals -> -3 is ~30 mins ago
        delta_cm = round((val_now - val_30m_ago) * 100, 1)

        latest_vals[sid] = val_now
        deltas_30m[sid] = delta_cm
        band = classify_level(val_now, cfg)

        sign = "+" if delta_cm >= 0 else ""
        report_lines.append(
            f"• {cfg['name']}: {val_now:.3f}m ({sign}{delta_cm}cm/30m) — {band}"
        )

        if sid in ("30098", "30096", "30099") and val_now >= cfg["p90"]:
            alerts.append(f"{cfg['name']} is {band} ({val_now:.3f}m)")

    # Detect probable Barrage gate opening (D/S jumps while U/S holds steady or drops)
    ds_jump = deltas_30m.get("30097", 0.0)
    us_delta = deltas_30m.get("30099", 0.0)
    if ds_jump >= DS_GATE_SPIKE_CM and us_delta <= 1.0:
        alerts.append(
            f"Probable Barrage gate opening: D/S +{ds_jump}cm in 30m (U/S {us_delta:+.1f}cm)"
        )

    # Estimated Corrib flow from Quincentennial Bridge
    est_flow = estimate_flow_m3s(latest_vals.get("30096", 0.55))
    report_lines.append(f"\nEst. River Flow: ~{est_flow} m³/s")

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
