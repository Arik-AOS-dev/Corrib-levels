# Corrib River Level & Flow Monitor (Galway Rowing Alerts)

Automated Python monitor that tracks live River Corrib water levels, hourly rate-of-change trends (`cm/hr`), relative OPW percentile bands, estimated river discharge (`m³/s`) with descriptive stream ratings, and probable Galway Barrage (Salmon Weir) gate openings—sending push notifications directly to mobile via **ntfy.sh**.

* **Created:** December 12, 2026
* **Attribution:** Built with assistance from **Google Gemini**
* **Data Source:** Office of Public Works (OPW) Hydrometric Network (`waterlevel.ie`)

---

## 1. Monitored OPW Stations

The script polls the official OPW 24-hour CSV endpoints every **15 minutes** via GitHub Actions:

| Station Name | OPW ID | Role in Rowing Assessment |
| :--- | :--- | :--- |
| **Dangan** | `30098` | Upper training stretch level & percentile band |
| **Quincentennial Bridge** | `30096` | Mid-course level, percentile band, and baseline for estimated flow (`m³/s`) |
| **Galway Barrage Upstream** | `30099` | Headwater pool level directly above the weir & club slipways |
| **Galway Barrage Downstream** | `30097` | Tailwater level below the weir; rapid rises indicate sluice gate openings |

---

## 2. How Alerts & Reports Work

1. **Daily Morning Report (`07:00 UTC`)**
   * Sends a summary every morning (7:00 AM GMT / 8:00 AM IST) showing current staff-gauge heights (`m`), hourly rate of change (`cm/hr`), relative percentile classifications (`NORMAL`, `ABOVE NORMAL`, `HIGH >90%`, `VERY HIGH >95%`, `AT/ABOVE RECORD MAX`), and estimated flow (`m³/s`) with a descriptive stream rating.
2. **Threshold-Crossing High-Water Alerts (With Cooldown)**
   * Triggers a high-priority push alert **only when** **Dangan**, **Quincentennial Bridge**, or **Barrage Upstream** crosses upward into `HIGH (>90%)`, `VERY HIGH (>95%)`, or `AT/ABOVE RECORD MAX`—preventing repeated 15-minute notifications once levels stabilize.
3. **Probable Barrage Gate-Opening Alerts**
   * Triggers a high-priority push alert when **Barrage Downstream (`30097`)** rises by **≥ 8.0 cm/hr** while **Barrage Upstream (`30099`)** holds steady or drops (`≤ +1.5 cm/hr`), firing once when the threshold is initially crossed.
4. **On-Demand Manual Check**
   * Triggering **Actions → Corrib River Monitor → Run workflow** always sends an immediate report to your phone, regardless of current river levels.

---

## 3. Flow Rate Estimation, Bands & Expected Accuracy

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

## 4. Repository Structure

```text
├── monitor.py                  # Main Python script fetching OPW CSVs & sending ntfy alerts
├── .github/
│   └── workflows/
│       └── check.yml           # GitHub Actions schedule (runs every 15 mins)
└── README.md                   # Documentation, flow methodology & maintenance guide
```

---

## 5. Setup & Maintenance

* **GitHub Secret (`NTFY_TOPIC`):** Stored under **Settings → Secrets and variables → Actions → Repository secrets**. Contains your private `ntfy.sh` topic name (without the `https://ntfy.sh` prefix).
* **Calibrating Thresholds:** Cross-check `p50`, `p90`, `p95`, and `max_rec` in `monitor.py` against [OPW Hydro-Data](https://waterlevel.ie) or your rowing club's internal red/amber flag staff-gauge rules.
* **GitHub Actions 60-Day Inactivity Pause:** GitHub automatically disables scheduled workflows on repositories with no commits after **60 days**. GitHub will email you beforehand; open the **Actions** tab, select **Corrib River Monitor**, and click **Enable workflow** to resume.
* **Spring High Tide Caveat:** Because **Barrage Downstream (`30097`)** is tidally influenced near Galway Bay, very high spring tides can occasionally mimic a gate-opening rise. Cross-check downstream spikes against upstream changes (`30099`) and Galway Harbour tide times.
