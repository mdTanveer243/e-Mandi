"""
Best Time to Sell Router
------------------------
GET  /ai/best-time-to-sell/summary  → key numbers for form tip / widget
"""

from fastapi import APIRouter, HTTPException, Query
import pandas as pd
import os

router = APIRouter()

# ── Paths ────────────────────────────────────────────────────────
BASE      = os.path.dirname(os.path.dirname(__file__))
DATA_PATH = os.path.join(BASE, "data", "crop_price_final.csv")

MONTH_NAMES = {
    1: "January", 2: "February",  3: "March",    4: "April",
    5: "May",     6: "June",      7: "July",      8: "August",
    9: "September", 10: "October", 11: "November", 12: "December",
}

# ── Pre-compute analytics on module import ───────────────────────
print("📊 Loading best-time analytics …")
_df = pd.read_csv(DATA_PATH)

_seasonal = (
    _df.groupby(["commodity_name", "state_name", "season"])["avg_modal_price"]
    .mean().round(2).reset_index()
    .rename(columns={"avg_modal_price": "avg_price"})
)
_monthly = (
    _df.groupby(["commodity_name", "state_name", "month_num"])["avg_modal_price"]
    .mean().round(2).reset_index()
    .rename(columns={"avg_modal_price": "avg_price"})
)

VALID_CROPS  = sorted(_df["commodity_name"].unique().tolist())
VALID_STATES = sorted(_df[_df["state_name"] != "India"]["state_name"].unique().tolist())

print("✅ Best-time analytics ready")


# ── Helpers ──────────────────────────────────────────────────────
def _validate(crop: str, state: str):
    errors = []
    if crop  not in VALID_CROPS:  errors.append(f"Unknown crop '{crop}'. Valid crops: /ai/options")
    if state not in VALID_STATES: errors.append(f"Unknown state '{state}'. Valid states: /ai/options")
    if errors:
        raise HTTPException(status_code=422, detail=errors)


def _get_rows(crop: str, state: str):
    s = _seasonal[(_seasonal["commodity_name"] == crop) & (_seasonal["state_name"] == state)]
    m = _monthly [(_monthly ["commodity_name"] == crop) & (_monthly ["state_name"] == state)]
    if s.empty:
        s = _seasonal[(_seasonal["commodity_name"] == crop) & (_seasonal["state_name"] == "India")]
    if m.empty:
        m = _monthly [(_monthly ["commodity_name"] == crop) & (_monthly ["state_name"] == "India")]
    return s, m


# ── Route ────────────────────────────────────────────────────────
@router.get("/best-time-to-sell/summary")
def best_time_summary(
    crop:  str = Query(..., description="e.g. Wheat"),
    state: str = Query(..., description="e.g. Punjab"),
):
    """
    Returns key numbers only — best season, best month, peak price, and price swing %.
    Call this when the farmer selects a crop + state on the listing form
    to show an inline tip like: 💡 Best time to sell: January (Rabi season, +9.6% vs lowest).
    """
    crop, state = crop.strip(), state.strip()
    _validate(crop, state)

    s_rows, m_rows = _get_rows(crop, state)
    if m_rows.empty:
        raise HTTPException(status_code=404, detail=f"No data found for {crop} in {state}")

    peak_row    = m_rows.loc[m_rows["avg_price"].idxmax()]
    low_price   = m_rows["avg_price"].min()
    best_season = s_rows.loc[s_rows["avg_price"].idxmax(), "season"] if not s_rows.empty else "N/A"
    swing       = round((float(peak_row["avg_price"]) - float(low_price)) / float(low_price) * 100, 1) if low_price > 0 else 0.0

    return {
        "crop":            crop,
        "state":           state,
        "best_season":     best_season,
        "best_month":      MONTH_NAMES[int(peak_row["month_num"])],
        "best_month_num":  int(peak_row["month_num"]),
        "peak_avg_price":  float(peak_row["avg_price"]),
        "price_swing_pct": swing,
        "currency":        "INR",
    }