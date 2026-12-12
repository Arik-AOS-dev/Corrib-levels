# Future Option: Club WhatsApp Group Integration & Cost Estimate

This document outlines how the **Corrib River Level & Flow Monitor** can be extended to post automated alerts and daily morning briefings directly into a club WhatsApp group, along with estimated annual running costs.

* **Created:** December 12, 2026
* **Attribution:** Prepared with assistance from **Google Gemini**

---

## 1. Technical Overview

Meta's official WhatsApp Business Cloud API does not support sending automated messages into standard WhatsApp groups. To post directly into a club WhatsApp group, the monitor must connect via a third-party WhatsApp Web gateway (such as **Green-API** or **Whapi.Cloud**) linked to a dedicated WhatsApp phone number.

### Recommended Architecture
1. **Dedicated Club SIM:** Register a standalone Irish pay-as-you-go SIM on WhatsApp (kept separate from any coach's or captain's personal number) and add it to the target club WhatsApp group.
2. **Gateway Connection:** Link that WhatsApp account via QR code to a gateway provider (**Green-API** or **Whapi.Cloud**) to obtain an API token and the group's chat ID (`...@g.us`).
3. **GitHub Secrets & Script Hook:** Store `WHAPI_TOKEN` (or provider credentials) and `WHAPI_GROUP_ID` as encrypted GitHub Repository Secrets, and add a `send_whatsapp()` POST call alongside `send_ntfy()` in `monitor.py`.

---

## 2. Estimated Annual Club Cost

| Expense Item | Budget Option (Green-API) | Mid-Range Option (Whapi.Cloud) | Notes |
| :--- | :--- | :--- | :--- |
| **WhatsApp Group Gateway** | **~$144 / yr** (~€135/yr at $12/mo) | **$348–$420 / yr** (~€325–€390/yr) | Flat rate per connected number; no per-message fees. *(Green-API also offers a limited free tier capped at 3 chats, though paid tiers are recommended for reliability.)* |
| **Dedicated Irish Prepay SIM** | **~€10–€20 / yr** | **~€10–€20 / yr** | Minimal top-up or chargeable activity once every 6 months to prevent number recycling. |
| **Compute & Data (GitHub + OPW)** | **€0 / yr** | **€0 / yr** | Covered by GitHub Actions free tier and OPW open data. |
| **Total Estimated Cost** | **~€145–€155 / year** | **~€335–€410 / year** | Equivalent to roughly **€12–€34 per month** for the entire club. |

---

## 3. Free Alternatives (€0 / Year)

Before committing club funds to a WhatsApp gateway, two zero-cost distribution options are already viable:
* **Shared `ntfy.sh` Topic (Active):** Unlimited club members can install the free **ntfy** mobile app (iOS/Android) and subscribe to the club's private topic name at no cost.
* **Telegram Group Bot:** Telegram's official Bot API natively supports posting into group chats for free with zero risk of account restrictions, though members must install Telegram.

---

## 4. Committee & Operational Caveats

* **Never Use a Personal Number:** Because third-party WhatsApp Web gateways automate a standard WhatsApp session, always use a dedicated club SIM so no member's personal WhatsApp account is ever at risk of automated-messaging restrictions.
* **Alert Discipline:** Keep the threshold-crossing cooldowns in `monitor.py` enabled so the club group only receives one morning briefing and high-signal alerts (rather than repeated 15-minute messages during sustained high water).
