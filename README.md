# Corrib River Level & Flow Monitor (Galway Rowing Alerts)

Automated Python monitor that tracks live River Corrib water levels, 30-minute rate-of-change trends, relative OPW percentile bands, estimated river discharge (m³/s), and probable Galway Barrage (Salmon Weir) gate openings—sending push notifications directly to mobile via **ntfy.sh**.

* **Created:** December 12, 2026
* **Attribution:** Built with assistance from **Google Gemini**
* **Data Source:** Office of Public Works (OPW) Hydrometric Network (`waterlevel.ie`)

---

## 1. Monitored OPW Stations

The script polls the official OPW 24-hour CSV endpoints every **15 minutes** via GitHub Actions:

| Station Name | OPW ID | Role in Rowing Assessment |
| :--- | :--- | :--- |
| **Dangan** | `30098` | Upper training stretch level & percentile band |
| **Quincentennial Bridge** | `30096` | Mid-course level, percentile band, and baseline for estimated flow (m³/s) |
| **Galway Barrage Upstream** | `30099` | Headwater pool level directly above the weir & club slipways |
| **Galway Barrage Downstream** | `30097` | Tailwater level below the weir; rapid rises indicate sluice gate openings |

---

## 2. How Alerts & Reports Work

1. **Daily Morning Report (`07:00 UTC`)**
   * Sends a summary every morning (7:00 AM GMT / 8:00 AM IST) showing current staff-gauge heights (m), 30-minute deltas (cm/30m), relative percentile classifications (`NORMAL`, `ABOVE NORMAL`, `HIGH >90%`, `VERY HIGH >95%`, `AT/ABOVE RECORD MAX`), and estimated flow.
2. **High-Water Alerts (`>= 90th Percentile`)**
   * Triggers a high-priority push alert if **Dangan**, **Quincentennial Bridge**, or **Barrage Upstream** reaches or exceeds its configured `p90` threshold.
3. **Probable Barrage Gate-Opening Alerts**
   * Triggers a high-priority push alert if **Barrage Downstream (`30097`)** rises by **≥ 6.0 cm in 30 minutes** while **Barrage Upstream (`30099`)** holds steady or drops (≤ +1.0 cm), signaling increased downstream draw/pull.
4. **On-Demand Manual Check**
   * Triggering **Actions → Corrib River Monitor → Run workflow** always sends an immediate report to your phone, regardless of current river levels.

---

## 3. Repository Structure

```text
├── monitor.py                  # Main Python script fetching OPW CSVs & sending ntfy alerts
├── .github/
│   └── workflows/
│       └── check.yml           # GitHub Actions schedule (runs every 15 mins)
└── README.md                   # Documentation & maintenance guide
```

---

## 4. Setup & Configuration

### GitHub Secrets
* **`NTFY_TOPIC`**: Stored under **Settings → Secrets and variables → Actions → Repository secrets**. Contains your private `ntfy.sh` topic string (without the `https://ntfy.sh` prefix).

### Adjustable Parameters in `monitor.py`
* **`STATIONS` dictionary (`p50`, `p90`, `p95`, `max_rec`)**: Reference levels in meters for each gauge. Cross-check against [OPW Hydro-Data](https://waterlevel.ie) or your rowing club's internal red/amber flag staff-gauge thresholds.
* **`DS_GATE_SPIKE_CM = 6.0`**: Minimum 30-minute downstream rise (in cm) required to flag a probable gate adjustment.
* **`DAILY_REPORT_HOUR_UTC = 7`**: UTC hour for the daily morning briefing.

---

## 5. Maintenance & Troubleshooting

* **GitHub Actions 60-Day Inactivity Pause:**
  GitHub automatically disables scheduled cron workflows on repositories with no commits after **60 days**. GitHub will email you before pausing; to re-enable, open the **Actions** tab, select **Corrib River Monitor**, and click **Enable workflow**.
* **Spring High Tide False Positives:**
  Because **Galway Barrage Downstream (`30097`)** is tidally influenced near Galway Bay, very high spring tides can occasionally mimic a gate-opening rise. Cross-check downstream spikes against upstream changes (`30099`) and Galway Harbour tide times.
* **Datum / Sensor Updates:**
  If OPW updates a station's staff datum or sensor channel (`_0001`), verify the live station page on `waterlevel.ie` and update the reference thresholds in `monitor.py`.
* **OPW Fair-Use Polling:**
  Keep the cron schedule at `*/15 * * * *` (every 15 minutes) or slower to respect OPW's open-data guidelines.
