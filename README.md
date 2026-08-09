# 🌾 E-Mandi — AI Intelligence Layer

> AI microservice backend for the **E-Mandi Agricultural Marketplace** — a Capstone-II project at IIT Patna.
> Built and maintained by [MD Tanveer](https://github.com/mdTanveer243)

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.0-009688?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![XGBoost](https://img.shields.io/badge/XGBoost-2.1.1-FF6600?style=flat)](https://xgboost.readthedocs.io)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![Render](https://img.shields.io/badge/Deployed%20on-Render-46E3B7?style=flat)](https://render.com)

---

## Overview

This repository contains the **intelligence layer** of E-Mandi — three independent AI services exposed through a single FastAPI application and deployed on Render. The services power smart features across the farmer-facing side of the platform:

- **Price prediction** — predicts a fair market price (₹/quintal) when a farmer is about to list a crop
- **Best time to sell** — tells a farmer the peak month to sell their crop in their state for maximum return
- **Crop recommendation** — ranks which crops are fetching the highest prices in a given state and season

The microservice architecture keeps all AI/ML logic fully decoupled from the main Express.js backend, allowing independent deployment, model updates, and scaling.

---

## Architecture

```
E-Mandi platform
│
├── React.js frontend        (Vercel)
├── Express.js backend       (Render)   ──→  calls this AI API
│
└── FastAPI AI layer         (Render)   ←─  this repo
    ├── routers/predict.py       POST /ai/predict
    ├── routers/best_time.py     GET  /ai/best-time-to-sell/summary
    └── routers/recommend.py     GET  /ai/recommend-crops/summary
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET`  | `/` | Health check + endpoint map |
| `POST` | `/ai/predict` | Predict crop price (₹/quintal) |
| `POST` | `/ai/predict/batch` | Predict prices for up to 50 crops at once |
| `GET`  | `/ai/options` | All valid crops, states, and seasons in one call |
| `GET`  | `/ai/options/districts?state=Punjab` | Districts for a given state |
| `GET`  | `/ai/best-time-to-sell/summary` | Best month + price swing % for a crop in a state |
| `GET`  | `/ai/recommend-crops/summary` | Top N crops by price for a state + season |

Interactive docs available at `/docs` once the server is running.

---

## Example Usage

**Price prediction — auto-fills the listing form:**
```bash
curl -X POST https://emandi-ai.onrender.com/ai/predict \
  -H "Content-Type: application/json" \
  -d '{"crop": "Wheat", "state": "Punjab", "district": "Amritsar", "season": "Rabi"}'
```
```json
{
  "predicted_price_per_quintal": 2993.10,
  "currency": "INR"
}
```

**Best time to sell — shown as a tip on the listing form:**
```bash
curl "https://emandi-ai.onrender.com/ai/best-time-to-sell/summary?crop=Wheat&state=Punjab"
```
```json
{
  "crop": "Wheat",
  "state": "Punjab",
  "best_season": "Rabi",
  "best_month": "January",
  "best_month_num": 1,
  "peak_avg_price": 2487.54,
  "price_swing_pct": 9.6,
  "currency": "INR"
}
```

**Crop recommendation — top crops widget on the farmer dashboard:**
```bash
curl "https://emandi-ai.onrender.com/ai/recommend-crops/summary?state=Punjab&season=Rabi&top_n=3"
```
```json
{
  "state": "Punjab",
  "season": "Rabi",
  "top_crops": [
    { "rank": 1, "crop": "Cotton",   "avg_price": 8610.40, "best_month": "October",  "price_swing_pct": 18.4, "insight": "Moderate variation (18.4%) — timing helps" },
    { "rank": 2, "crop": "Wheat",    "avg_price": 2487.54, "best_month": "January",  "price_swing_pct": 9.6,  "insight": "Stable prices (9.6% swing) — consistent returns year-round" },
    { "rank": 3, "crop": "Groundnut","avg_price": 7561.68, "best_month": "November", "price_swing_pct": 22.1, "insight": "High volatility (22.1%) — sell at peak for best returns" }
  ]
}
```

---

## Model Details

| Property | Value |
|----------|-------|
| Algorithm | XGBRegressor (XGBoost) |
| Training rows | 656,536 |
| Features | crop, state, district, season, month, year |
| Target | Average modal price (₹/quintal) |
| R² score | **0.9623** |
| MAE | **~₹650/quintal** |
| Training time | ~25 seconds (parallel, all CPU cores) |

The model is trained on `crop_price_final.csv` — a dataset built from:
- **Agmarknet** historical monthly price data (2010–2025), covering 16 crops at the national level
- **Daily Price Report XLSX** (May 2025–May 2026) from official market data, covering Maize prices across 21 states, 293 districts, and 1,096 markets
- Regional price factors derived from real state-level Maize data, applied to estimate state-level prices for the remaining 15 crops

The `.joblib` files are **not committed** to this repo. They are generated automatically on first startup from the CSV.

---

## Dataset Coverage

- **16 crops** — Wheat, Rice, Maize, Cotton, Groundnut, Sugarcane, Jowar (Sorghum), Barley, Millets, Sunflower, Turmeric, Ginger (Dry), Coconut, Coffee, Tea, Sugar
- **21 states** — Andhra Pradesh, Arunachal Pradesh, Assam, Chattisgarh, Gujarat, Haryana, Karnataka, Madhya Pradesh, Maharashtra, Manipur, NCT of Delhi, Nagaland, Odisha, Pondicherry, Punjab, Rajasthan, Tamil Nadu, Telangana, Uttar Pradesh, Uttarakhand, West Bengal
- **293 districts** across all 21 states
- **3 seasons** — Kharif (Jun–Nov), Rabi (Nov–Apr), Zaid (Apr–Jun)
- **Time range** — 2010 to 2026

---

## Project Structure

```
emandi-ai/
├── app.py                   ← FastAPI entry point, mounts all routers
├── requirements.txt
├── render.yaml              ← Render deployment config
├── .gitignore
├── routers/
│   ├── __init__.py
│   ├── predict.py           ← Price prediction + /options endpoints
│   ├── best_time.py         ← Best time to sell analytics
│   └── recommend.py         ← Crop recommendation analytics
└── data/
    └── crop_price_final.csv ← Training dataset (committed)
```

> `crop_price_model.joblib`, `label_encoders.joblib`, and `model_meta.joblib` are generated at runtime and excluded from git via `.gitignore`.

---

## Local Setup

### 1. Clone the repo
```bash
git clone https://github.com/mdTanveer243/emandi-ai.git
cd emandi-ai
```

### 2. Create a virtual environment
```bash
python3 -m venv venv
source venv/bin/activate        # Mac / Linux
venv\Scripts\activate           # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the server
```bash
uvicorn app:app --reload --port 8000
```

### 5. Open interactive docs
```
http://localhost:8000/docs
```

**First run** trains the XGBoost model automatically (~25 seconds):
```
🔄 Training XGBoost model …
✅ Model trained — MAE: ₹650  R²: 0.9623
INFO: Application startup complete.
```

Every subsequent run loads the saved `.joblib` files and starts instantly.

---

## Deployment on Render

This repo includes a `render.yaml` config. To deploy:

1. Push this repo to GitHub
2. Go to [render.com](https://render.com) → New → Web Service → connect the repo
3. Render auto-detects `render.yaml` — all fields are pre-filled
4. Add one environment variable: `PYTHON_VERSION = 3.11.0`
5. Click Deploy

Live URL format: `https://emandi-ai.onrender.com`

> **Free tier note:** Render's free tier spins down after 15 minutes of inactivity. Use [UptimeRobot](https://uptimerobot.com) (free) to ping `/` every 5 minutes and keep the service warm.

---

## Integration with Express Backend

Add the AI service base URL to your Express `.env`:

```env
AI_API_BASE_URL=https://emandi-ai.onrender.com
```

Call from Node.js:
```javascript
// Auto-fill price on farmer listing form
const res = await fetch(`${process.env.AI_API_BASE_URL}/ai/predict`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ crop, state, district, season }),
});
const { predicted_price_per_quintal } = await res.json();
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| API framework | FastAPI 0.115.0 |
| ML model | XGBoost 2.1.1 |
| Encoders & metrics | scikit-learn 1.5.2 |
| Data processing | pandas 2.2.3, NumPy 1.26.4 |
| Model persistence | joblib 1.4.2 |
| Excel reading | openpyxl 3.1.5 |
| Schema validation | Pydantic 2.9.2 |
| Server | Uvicorn (ASGI) |
| Deployment | Render |

---

## Part of E-Mandi Capstone Project

| Member | Role |
|--------|------|
| Mallepula Prajwal | Full-stack — React.js frontend + Express.js backend |
| Aryan Malik | Frontend UI/UX design and implementation |
| **MD Tanveer** | **AI microservices — this repo** |
| Aditi Mandal | Computer vision quality grading + demand forecasting |

**Institution:** IIT Patna · Hybrid UG in Computer Science & Data Analytics
**Project:** Capstone-II · Group No. 90 · May 2026

---

## Author

**MD Tanveer**
B.S. Computer Science & Data Analytics, IIT Patna
GitHub: [@mdTanveer243](https://github.com/mdTanveer243)
Email: tanveersiddiqui243@gmail.com
