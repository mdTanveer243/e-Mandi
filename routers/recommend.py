"""
Crop Recommendation Router
--------------------------
GET  /ai/recommend-crops/summary  → top-N crops for a state + season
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
print("📊 Loading crop-recommendation analytics …")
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

VALID_STATES  = sorted(_df[_df["state_name"] != "India"]["state_name"].unique().tolist())
VALID_SEASONS = ["Kharif", "Rabi", "Zaid"]

print("✅ Crop-recommendation analytics ready")


# ── Helpers ──────────────────────────────────────────────────────
def _validate(state: str, season: str):
    errors = []
    if state  not in VALID_STATES:  errors.append(f"Unknown state '{state}'. Valid states: /ai/options")
    if season not in VALID_SEASONS: errors.append("Season must be Kharif, Rabi, or Zaid")
    if errors:
        raise HTTPException(status_code=422, detail=errors)


def _swing(crop: str, state: str) -> float:
    m = _monthly[(_monthly["commodity_name"] == crop) & (_monthly["state_name"] == state)]
    if m.empty:
        m = _monthly[(_monthly["commodity_name"] == crop) & (_monthly["state_name"] == "India")]
    if m.empty:
        return 0.0
    hi, lo = m["avg_price"].max(), m["avg_price"].min()
    return round((hi - lo) / lo * 100, 1) if lo > 0 else 0.0


def _best_month(crop: str, state: str) -> str:
    m = _monthly[(_monthly["commodity_name"] == crop) & (_monthly["state_name"] == state)]
    if m.empty:
        m = _monthly[(_monthly["commodity_name"] == crop) & (_monthly["state_name"] == "India")]
    if m.empty:
        return "N/A"
    return MONTH_NAMES[int(m.loc[m["avg_price"].idxmax(), "month_num"])]


# ── Route ────────────────────────────────────────────────────────
@router.get("/recommend-crops/summary")
def recommend_summary(
    state:  str = Query(..., description="e.g. Punjab"),
    season: str = Query(..., description="Kharif | Rabi | Zaid"),
    top_n:  int = Query(3,   description="Number of crops to return (default 3)"),
):
    """
    Returns top N crops ranked by average historical price for a given state + season.
    Call this on the farmer dashboard to show a 'Top crops this season' widget.
    Each crop includes its best sell month and a price stability insight.
    """
    state, season = state.strip(), season.strip()
    _validate(state, season)

    rows = (
        _seasonal[(_seasonal["state_name"] == state) & (_seasonal["season"] == season)]
        .sort_values("avg_price", ascending=False)
        .head(top_n)
    )
    if rows.empty:
        raise HTTPException(status_code=404, detail=f"No data found for {state} in {season} season")

    top_crops = []
    for i, (_, row) in enumerate(rows.iterrows()):
        crop  = row["commodity_name"]
        swing = _swing(crop, state)
        top_crops.append({
            "rank":             i + 1,
            "crop":             crop,
            "avg_price":        float(row["avg_price"]),
            "currency":         "INR",
            "best_month":       _best_month(crop, state),
            "price_swing_pct":  swing,
            "insight": (
                f"High volatility ({swing}%) — sell at peak"  if swing >= 20
                else f"Moderate variation ({swing}%)"          if swing >= 8
                else f"Stable prices ({swing}% swing)"
            ),
        })

    return {
        "state":      state,
        "season":     season,
        "top_crops":  top_crops,
    }