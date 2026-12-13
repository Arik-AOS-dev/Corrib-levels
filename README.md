# Corrib River Level & Flow Monitor (Galway Rowing Alerts & Dashboard)

Automated Python monitor and live GitHub Pages dashboard tracking River Corrib water levels, 1-hour and 12-hour rate-of-change trends (`cm`), relative OPW percentile bands, estimated river discharge (`m³/s`) with descriptive stream ratings, and probable Galway Barrage (Salmon Weir) gate openings—with push notifications delivered via **ntfy.sh**.

* **Created:** December 12, 2026
* **Attribution:** Built with assistance from **Google Gemini**
* **Data Source:** Office of Public Works (OPW) Hydrometric Network (`waterlevel.ie`)
* **Future Club Distribution Option:** See [`WHATSAPP_OPTION.md`](./WHATSAPP_OPTION.md) for WhatsApp group integration notes and annual cost estimates.

---

## 1. Monitored OPW Stations

The script polls the official OPW 24-hour CSV endpoints (which log readings at 15-minute intervals) every **30 minutes** via GitHub Actions:

| Station Name | OPW ID | Role in Rowing Assessment |
| :--- | :--- | :--- |
| **Dangan** | `30098` | Upper training stretch level & percentile band |
| **Quincentennial Bridge** | `30096` | Mid-course level, percentile band, and baseline for estimated flow (`m³/s`) |
| **Galway Barrage Upstream** | `30099` | Headwater pool level directly above the weir & club slipways |
| **Galway Barrage Downstream** | `30097` | Tidally influenced tailwater level below the weir; rapid rises indicate sluice gate openings |

---

## 2. Live Web Dashboard (`GitHub Pages`)

The repository includes a lightweight, zero-dependency dashboard (`index.html`) backed by `data.json` (automatically refreshed every 30 minutes by GitHub Actions):
* **Live Overview:** Displays current estimated discharge (`m³/s`), stream rating, Barrage gate status, and individual station cards showing current staff-gauge height (`m`), 1-hour change (`cm`), and 12-hour change (`cm`).
* **Dual-Axis 12-Hour Trend Chart:** Plots the past 12 hours of 15-minute OPW readings—using the **left Y-axis** for the three upstream stations (`30098`, `30096`, `30099`) and a dedicated **right Y-axis** (dashed line) for **Barrage Downstream (`30097`)** so ~1–2 m Galway Bay tidal cycles don't flatten smaller upstream changes.
* **Hosting:** Served directly from the `main` branch (`/ (root)`) via **Settings → Pages** at `https://<your-github-username>.github.io/Corrib-levels/`.

---

## 3. How Push Alerts & Reports Work (`ntfy.sh`)

1. **Daily Morning Report (`07:00 Europe/Dublin`)**
   * Sends one briefing each morning on the first workflow run at or after **07:00 Irish local time** (automatically adjusting between GMT and IST).
   * Tracks `last_morning_report_date` inside `data.json` so GitHub Actions queue delays never cause missed reports or duplicate messages, and stamps every notification with the exact Irish date and time.
2. **Threshold-Crossing High-Water Alerts (With Cooldown)**
   * Triggers a high-priority push alert **only when** **Dangan**, **Quincentennial Bridge**, or **Barrage Upstream** crosses upward into `HIGH (>90%)`, `VERY HIGH (>95%)`, or `AT/ABOVE RECORD MAX`—preventing repeated notifications once levels stabilize.
3. **Probable Barrage Gate-Opening Alerts**
   * Triggers a high-priority push alert when **Barrage Downstream (`30097`)** rises by **≥ 8.0 cm/hr** while **Barrage Upstream (`30099`)** holds steady or drops (`≤ +1.5 cm/hr`), firing once when the threshold is initially crossed.
4. **On-Demand & Push-Triggered Checks**
   * Triggering **Actions → Corrib River Monitor → Run workflow**—or pushing an update to `monitor.py`—immediately runs the script, refreshes `data.json`, and sends a report.

---

## 4. Flow Rate Estimation, Bands & Expected Accuracy

### How Flow (`m³/s`) Is Calculated
Because the OPW real-time feed for Quincentennial Bridge (`30096`) publishes water level (stage, h, in meters) rather than live volumetric discharge, the script estimates flow using a standard **power-law stage–discharge rating formula**:

\[Q = C \cdot (h - h_0)^b\]

* **Q**: Estimated river discharge in cubic meters per second (m³/s).
* **h**: Live water level at Quincentennial Bridge (`30096`).
* **h₀ (`0.10 m`)**: Effective zero-flow gauge offset.
* **C (`165.0`) & b (`1.65`)**: Empirical channel-geometry coefficients scaled to typical River Corrib discharge ranges (~15–20 m³/s in summer low flow up to ~200+ m³/s in winter flood).

### Descriptive Flow Bands
To make the numeric discharge easier to interpret before an outing, `classify_flow()` maps the estimated `m³/s` against Quincentennial Bridge's historical stage percentiles—including granular sub-bands between 50% and 90%:

| Quincentennial Stage (`m`) | Est. Discharge (`m³/s`) | Flow Description Label |
| :--- | :--- | :--- |
| `< 0.55 m` (`< p50`) | `< 45.0 m³/s` | `NORMAL / LIGHT STREAM (<50%)` |
| `0.55 – 0.65 m` (`50–70%`) | `45.0 – 61.9 m³/s` | `MODERATE STREAM (50-70%)` |
| `0.65 – 0.72 m` (`70–80%`) | `62.0 – 74.9 m³/s` | `FRESH / STRONG STREAM (70-80%)` |
| `0.72 – 0.78 m` (`80–90%`) | `75.0 – 86.9 m³/s` | `HEAVY STREAM (80-90%)` |
| `0.78 – 0.90 m` (`90–95%`) | `87.0 – 113.9 m³/s` | `HIGH FLOW (>90%)` |
| `0.90 – 1.25 m` (`95%–Max`) | `114.0 – 207.9 m³/s` | `VERY HIGH / FLOOD FLOW (>95%)` |
| `≥ 1.25 m` (`≥ Max`) | `≥ 208.0 m³/s` | `EXTREME / RECORD FLOOD` |

### Expected Accuracy & Limitations
* **Directional & Trend Accuracy (High):** The estimate reliably reflects **relative changes in current strength** from day to day and hour to hour—useful for comparing today's stream against previous outings.
* **Absolute Volumetric Accuracy (±15% to ±30%):** Treat the `m³/s` figure as an **informed approximation rather than an official OPW gauged discharge**, for two main reasons:
  1. **Barrage Gate Regulation (Backwater Effect):** Because the 16 hydraulic gates at the Galway Barrage actively impound and release water just downstream, the relationship between water height and water velocity is not fixed. Opening several gates can increase stream velocity while *lowering* or holding upstream stage steady—a condition where stage-only formulas underestimate true flow.
  2. **Uncalibrated Coefficients:** Until calibrated directly against historical paired stage–discharge gaugings from the [OPW Hydro-Data portal](https://waterlevel.ie) (such as Wolfe Tone Bridge `30061` / Dangan `30098`), the default constants provide a realistic order-of-magnitude estimate rather than an exact hydrographic measurement.

---

## 5. Repository Structure

```text
├── monitor.py                  # Python script fetching OPW CSVs, writing data.json & sending ntfy alerts
├── data.json                   # Auto-generated JSON snapshot powering the web dashboard (updated every 30m)
├── index.html                  # GitHub Pages dashboard with station cards & dual-axis 12-hour trend chart
├── .github/
│   └── workflows/
│       └── check.yml           # GitHub Actions schedule (runs every 30 mins & on monitor.py push)
├── WHATSAPP_OPTION.md          # Club WhatsApp group gateway integration notes & annual cost estimate
└── README.md                   # Documentation, flow methodology & maintenance guide
```

---

## 6. Setup & Maintenance

* **GitHub Secret (`NTFY_TOPIC`):** Stored under **Settings → Secrets and variables → Actions → Repository secrets**. Contains your private `ntfy.sh` topic name (without the `https://ntfy.sh` prefix).
* **Calibrating Thresholds:** Cross-check `p50`, `p90`, `p95`, and `max_rec` in `monitor.py` against [OPW Hydro-Data](https://waterlevel.ie) or your rowing club's internal red/amber flag staff-gauge rules.
* **Workflow Activity:** Because `check.yml` commits updated `data.json` snapshots when river readings change, the repository stays active automatically without hitting GitHub's 60-day inactivity pause.
* **Spring High Tide Caveat:** Because **Barrage Downstream (`30097`)** is tidally influenced near Galway Bay, very high spring tides can occasionally mimic a gate-opening rise. Use the dual-axis 12-hour chart to compare downstream tidal curves against upstream changes (`30099`).
