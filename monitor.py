import csv
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
DUBLIN_TZ = ZoneInfo("Europe/Dublin")

STATIONS = {
    "30098": {"name": "Dangan", "p50": 0.45, "p90": 0.72, "p95": 0.85, "max_rec": 1.25},
    "30096": {"name": "Quincentennial Bridge", "p50": 0.55, "p90": 0.80, "p95": 0.92, "max_rec": 1.30},
    "30099": {"name": "Barrage Upstream", "p50": 0.22, "p90": 0.42, "p95": 0.55, "max_rec": 0.85},
    "30097": {"name": "Barrage Downstream", "p50": 1.50, "p90": 2.45, "p95": 2.75, "max_rec": 3.20},
}

UPSTREAM_IDS = ("30098", "30096", "30099")
DS_GATE_SPIKE_CM_HR = 8.0
MORNING_REPORT_HOUR_LOCAL = 7

def build_csv_url(station_id, sensor_code="0001"):
    return "https://waterlevel.ie" + "/data/day/" + f"{station_id}_{sensor_code}.csv"

def fetch_series(station_id, sensor_code="0001"):
    url = build_csv_url(station_id, sensor_code)
    req = urllib.request.Request(url, headers={"User-Agent": "CorribRowingMonitor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            lines = resp.read().decode("utf-8").splitlines()
    except urllib.error.HTTPError as e:
        print(f"Warning: {url} returned HTTP {e.code}")
        return []
    except Exception as e:
        print(f"Warning: failed to fetch {url}: {e}")
        return []
    rows = []
    for row in csv.reader(lines):
        if len(row) >= 2 and row[0][:4].isdigit():
            try:
                val = float(row[1])
                if sensor_code == "0002" and (val < -5.0 or val > 40.0):
                    continue
                rows.append((row[0], val))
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

def load_previous_state():
    if not os.path.exists("data.json"):
        return {}
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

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
    prev_state = load_previous_state()
    last_report_date = prev_state.get("last_morning_report_date", "")

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(DUBLIN_TZ)
    today_local_str = now_local.strftime("%Y-%m-%d")
    stamp_local = now_local.strftime("%a %d %b %Y, %H:%M %Z")

    report_lines = [f"Time: {stamp_local}\n"]
    alerts = []
    latest_vals = {}
    deltas_hr = {}
    prev_deltas_hr = {}
    dashboard_stations = {}

    for sid, cfg in STATIONS.items():
        series = fetch_series(sid, "0001")
        if len(series) < 6:
            report_lines.append(f"• {cfg['name']}: No recent data")
            continue

        ts_now, val_now = series[-1]
        _, val_prev = series[-2]
        _, val_1hr_ago = series[-5]
        _, val_75m_ago = series[-6]

        # 24 hours ago = 96 x 15-min intervals (fallback to oldest available)
        idx_24hr = -97 if len(series) >= 97 else 0
        _, val_24hr_ago = series[idx_24hr]

        delta_cm_hr = round((val_now - val_1hr_ago) * 100, 1)
        prev_delta_cm_hr = round((val_prev - val_75m_ago) * 100, 1)
        delta_cm_24hr = round((val_now - val_24hr_ago) * 100, 1)

        latest_vals[sid] = val_now
        deltas_hr[sid] = delta_cm_hr
        prev_deltas_hr[sid] = prev_delta_cm_hr
        band = classify_level(val_now, cfg)

        sign = "+" if delta_cm_hr >= 0 else ""
        report_lines.append(
            f"• {cfg['name']}: {val_now:.3f}m ({sign}{delta_cm_hr}cm/hr) — {band}"
        )

        recent_24h = [{"t": t, "v": v} for t, v in series[-97:]]
        dashboard_stations[sid] = {
            "name": cfg["name"],
            "timestamp": ts_now,
            "level_m": round(val_now, 3),
            "delta_1h_cm": delta_cm_hr,
            "delta_24h_cm": delta_cm_24hr,
            "band": band,
            "severity": severity_rank(val_now, cfg),
            "p50": cfg["p50"],
            "p90": cfg["p90"],
            "p95": cfg["p95"],
            "max_rec": cfg["max_rec"],
            "history_24h": recent_24h,
        }

        if sid in UPSTREAM_IDS:
            if severity_rank(val_now, cfg) > severity_rank(val_prev, cfg):
                alerts.append(f"{cfg['name']} crossed into {band} ({val_now:.3f}m)")

    # Fetch upstream water temperatures (sensor 0002)
    temp_series_by_id = {}
    latest_temps = {}
    for sid in UPSTREAM_IDS:
        t_series = fetch_series(sid, "0002")
        if t_series:
            temp_series_by_id[sid] = t_series[-97:]
            latest_temps[sid] = round(t_series[-1][1], 1)

    dangan_temp = latest_temps.get("30098")
    upstream_avg_temp = (
        round(sum(latest_temps.values()) / len(latest_temps), 1)
        if latest_temps
        else None
    )

    # Build 24h temperature history (Dangan + Upstream Avg aligned by timestamp)
    temp_by_ts = {}
    for sid, pts in temp_series_by_id.items():
        for ts, val in pts:
            temp_by_ts.setdefault(ts, {})[sid] = val

    temp_history_24h = []
    for ts in sorted(temp_by_ts.keys())[-97:]:
        readings = temp_by_ts[ts]
        avg_val = round(sum(readings.values()) / len(readings), 1)
        dangan_val = round(readings["30098"], 1) if "30098" in readings else None
        temp_history_24h.append({"t": ts, "avg": avg_val, "dangan": dangan_val})

    temp_24h_delta = None
    if len(temp_history_24h) >= 2 and upstream_avg_temp is not None:
        temp_24h_delta = round(upstream_avg_temp - temp_history_24h[0]["avg"], 1)

    ds_jump = deltas_hr.get("30097", 0.0)
    prev_ds_jump = prev_deltas_hr.get("30097", 0.0)
    us_delta = deltas_hr.get("30099", 0.0)
    gate_alert_active = (ds_jump >= DS_GATE_SPIKE_CM_HR and us_delta <= 1.5)

    if gate_alert_active and prev_ds_jump < DS_GATE_SPIKE_CM_HR:
        alerts.append(
            f"Probable Barrage gate opening: D/S +{ds_jump}cm/hr (U/S {us_delta:+.1f}cm/hr)"
        )

    est_flow = estimate_flow_m3s(latest_vals.get("30096", 0.55))
    flow_band = classify_flow(est_flow)
    report_lines.append(f"\nEst. River Flow: ~{est_flow} m³/s — {flow_band}")

    if upstream_avg_temp is not None:
        if dangan_temp is not None and len(latest_temps) > 1:
            report_lines.append(
                f"Water Temp: {dangan_temp:.1f}°C at Dangan (Upstream avg: {upstream_avg_temp:.1f}°C)"
            )
        elif dangan_temp is not None:
            report_lines.append(f"Water Temp (Dangan): {dangan_temp:.1f}°C")
        else:
            report_lines.append(f"Water Temp (Upstream avg): {upstream_avg_temp:.1f}°C")

    is_morning_due = (
        now_local.hour >= MORNING_REPORT_HOUR_LOCAL
        and last_report_date != today_local_str
    )
    is_manual_test = (os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch")

    if alerts:
        title = "Corrib Flow / Gate Alert"
        body = "ALERTS:\n" + "\n".join(f"⚠️ {a}" for a in alerts) + "\n\nCURRENT LEVELS:\n" + "\n".join(report_lines)
        send_ntfy(title, body, priority="high")
    elif is_morning_due or is_manual_test:
        title = "Corrib Rowing Report"
        body = "\n".join(report_lines)
        send_ntfy(title, body, priority="default")

    if is_morning_due:
        last_report_date = today_local_str

    dashboard_payload = {
        "updated_utc": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "updated_local": stamp_local,
        "last_morning_report_date": last_report_date,
        "flow_m3s": est_flow,
        "flow_band": flow_band,
        "water_temp": {
            "dangan_c": dangan_temp,
            "upstream_avg_c": upstream_avg_temp,
            "by_station_c": latest_temps,
            "delta_24h_c": temp_24h_delta,
            "history_24h": temp_history_24h,
        },
        "gate_spike_active": gate_alert_active,
        "gate_note": (
            f"Probable gate opening detected (D/S {ds_jump:+.1f} cm/hr, U/S {us_delta:+.1f} cm/hr)"
            if gate_alert_active
            else f"Normal gate regulation (D/S {ds_jump:+.1f} cm/hr, U/S {us_delta:+.1f} cm/hr)"
        ),
        "stations": dashboard_stations,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(dashboard_payload, f, indent=2)

if __name__ == "__main__":
    main()
