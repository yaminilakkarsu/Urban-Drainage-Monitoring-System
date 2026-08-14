# 🌊 UDIRMS – Urban Drainage Issue Reporting & Monitoring System
### Flask + MongoDB + HTML/CSS/JS | Warangal Municipal Corporation

---

## 📁 Project Structure
```
udirms/
├── app.py                  ← Flask backend (all APIs + notifications)
├── requirements.txt
├── .env                    ← MongoDB URI, JWT secret
└── templates/
    ├── index.html          ← Landing page (portal selector)
    ├── citizen.html        ← Citizen portal
    └── corporator.html     ← Corporator portal
```

---

## ⚙️ Setup

```bash
# 1. Start MongoDB
mongod

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate   # Mac/Linux

# 3. Install packages
pip install -r requirements.txt

# 4. Run
python app.py
```
Open → **http://localhost:5000**

---

## 🔑 Credentials

### Citizens — Register via /citizen portal (stored in MongoDB)

### Corporators — Fixed credentials:
| Area | Email | Password |
|------|-------|----------|
| KU (Div 1) | ku@admin.com | 1234 |
| Gopalpur (Div 2) | gopalpur@admin.com | 1234 |
| Waddepally (Div 3) | waddepally@admin.com | 1234 |
| Hanamkonda (Div 4) | hanamkonda@admin.com | 1234 |

---

## ✅ Features

| Feature | Detail |
|---------|--------|
| **Auto GPS** | Location captured automatically when citizen opens Report form — no button needed |
| **Exact GPS coordinates** | lat/lng to 6 decimal places via browser Geolocation API |
| **Reverse geocoding** | Full address via OpenStreetMap Nominatim |
| **Google Maps link** | Corporator gets clickable "Open in Maps" link with exact pin |
| **GPS accuracy badge** | 🟢 High / 🟡 Medium / 🔴 Low indicator shown in admin table |
| **Notifications in MongoDB** | All events stored → both citizen & corporator get notified |
| **Notification events** | Issue created, in-progress, resolved (proof), confirmed, delete-request, delete-approved, delete-rejected, welcome |
| **Notification polling** | Frontend polls every 15 seconds for new notifications |
| **Proof-based resolution** | Corporator uploads proof → citizen confirms → status = Confirmed |
| **Delete protection** | Corporator can only REQUEST deletion; citizen must approve/reject |
| **Eye icon on passwords** | All password fields have show/hide toggle |
| **OTP signup** | Citizens: Name+Phone+Email → OTP → Password → Account created in MongoDB |
| **Separate portals** | `/citizen` and `/corporator` are completely separate pages |
| **No fake data** | Starts completely empty |

---

## 🔔 Notification Matrix

| Event | Citizen | Corporator |
|-------|---------|------------|
| Account created | ✅ Welcome notif | — |
| Complaint submitted | ✅ Confirmation | ✅ New complaint alert |
| Status → In Progress | ✅ Update | ✅ Confirmation |
| Proof uploaded (Resolved) | ✅ "Please confirm" | ✅ Confirmation |
| Citizen confirms resolution | ✅ Thank you | ✅ "Great work!" |
| Delete requested | ✅ "Approve/Reject" | ✅ Confirmation |
| Citizen approves delete | ✅ Confirmed | ✅ Approved |
| Citizen rejects delete | ✅ Retained | ✅ Rejected |
