"""
Price Prediction Router
-----------------------
POST /ai/predict        → predicted price for one crop
POST /ai/predict/batch  → up to 50 predictions at once
GET  /ai/options        → crops + states + seasons in one call
GET  /ai/options/districts?state=X → districts for a given state
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from enum import Enum
import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score
import joblib, os, datetime

router = APIRouter()

# ── Paths ────────────────────────────────────────────────────────
BASE       = os.path.dirname(os.path.dirname(__file__))
DATA_PATH  = os.path.join(BASE, "data", "crop_price_final.csv")
MODEL_PATH = os.path.join(BASE, "crop_price_model.joblib")
ENC_PATH   = os.path.join(BASE, "label_encoders.joblib")
META_PATH  = os.path.join(BASE, "model_meta.joblib")

# ── Schemas ──────────────────────────────────────────────────────
class Season(str, Enum):
    kharif = "Kharif"
    rabi   = "Rabi"
    zaid   = "Zaid"


class PredictionRequest(BaseModel):
    crop: str
    state: str
    district: str
    season: Season

    model_config = {
        "json_schema_extra": {
            "example": {
                "crop": "Wheat",
                "state": "Punjab",
                "district": "Amritsar",
                "season": "Rabi"
            }
        }
    }


class PredictionResponse(BaseModel):
    predicted_price_per_quintal: float
    currency: str = "INR"


# ── Train ────────────────────────────────────────────────────────
def train_and_save():
    print("🔄 Training XGBoost model …")
    df = pd.read_csv(DATA_PATH)
    df["avg_min_price"] = df["avg_min_price"].fillna(df["avg_modal_price"])
    df["avg_max_price"] = df["avg_max_price"].fillna(df["avg_modal_price"])

    le_crop     = LabelEncoder().fit(df["commodity_name"].unique())
    le_state    = LabelEncoder().fit(df["state_name"].unique())
    le_district = LabelEncoder().fit(df["district_name"].unique())
    le_season   = LabelEncoder().fit(df["season"].unique())

    X = np.column_stack([
        le_crop.transform(df["commodity_name"]),
        le_state.transform(df["state_name"]),
        le_district.transform(df["district_name"]),
        le_season.transform(df["season"]),
        df["month_num"].values,
        df["year"].values,
    ])
    y = df["avg_modal_price"].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.15, random_state=42)

    model = XGBRegressor(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.8,
        n_jobs=-1,
        tree_method="hist",
        random_state=42,
        verbosity=0,
    )
    model.fit(X_train, y_train)
    preds = model.predict(X_test)

    joblib.dump(model, MODEL_PATH)
    joblib.dump({
        "crop": le_crop, "state": le_state,
        "district": le_district, "season": le_season,
    }, ENC_PATH)
    joblib.dump({
        "mae":        round(mean_absolute_error(y_test, preds), 2),
        "mape":       round(mean_absolute_percentage_error(y_test, preds) * 100, 2),
        "r2":         round(r2_score(y_test, preds), 4),
        "crops":      sorted(le_crop.classes_.tolist()),
        "states":     sorted(le_state.classes_.tolist()),
        "districts":  sorted(le_district.classes_.tolist()),
        "seasons":    ["Kharif", "Rabi", "Zaid"],
        "train_rows": len(X_train),
    }, META_PATH)
    print(f"✅ Model trained — MAE: ₹{round(mean_absolute_error(y_test, preds), 2)}  R²: {round(r2_score(y_test, preds), 4)}")
    return model, {"crop": le_crop, "state": le_state, "district": le_district, "season": le_season}


# ── Load or train on module import ───────────────────────────────
if all(os.path.exists(p) for p in [MODEL_PATH, ENC_PATH, META_PATH]):
    _model    = joblib.load(MODEL_PATH)
    _encoders = joblib.load(ENC_PATH)
    _meta     = joblib.load(META_PATH)
else:
    _model, _encoders = train_and_save()
    _meta = joblib.load(META_PATH)

# State → districts lookup
_geo = pd.read_csv(DATA_PATH, usecols=["state_name", "district_name"]).drop_duplicates()
STATE_DISTRICTS: dict[str, list[str]] = (
    _geo[_geo["state_name"] != "India"]
    .groupby("state_name")["district_name"]
    .apply(lambda x: sorted(x.unique().tolist()))
    .to_dict()
)

SEASON_MONTH = {"Kharif": 9, "Rabi": 1, "Zaid": 5}


# ── Helpers ──────────────────────────────────────────────────────
def _validate(crop: str, state: str, district: str):
    errors = []
    if crop     not in _encoders["crop"].classes_:     errors.append(f"Unknown crop '{crop}'. Valid crops: /ai/options")
    if state    not in _encoders["state"].classes_:    errors.append(f"Unknown state '{state}'. Valid states: /ai/options")
    if district not in _encoders["district"].classes_: errors.append(f"Unknown district '{district}'. Valid districts: /ai/options/districts?state={state}")
    if errors:
        raise HTTPException(status_code=422, detail=errors)


def _predict(crop: str, state: str, district: str, season: str) -> float:
    X = np.array([[
        _encoders["crop"].transform([crop])[0],
        _encoders["state"].transform([state])[0],
        _encoders["district"].transform([district])[0],
        _encoders["season"].transform([season])[0],
        SEASON_MONTH[season],
        datetime.datetime.now().year,
    ]])
    return round(float(_model.predict(X)[0]), 2)


# ── Routes ───────────────────────────────────────────────────────
@router.post("/predict", response_model=PredictionResponse)
def predict_price(req: PredictionRequest):
    """
    Predict modal price (₹/quintal) for a crop.
    Called automatically when a farmer fills the listing form.
    """
    crop, state, district, season = (
        req.crop.strip(), req.state.strip(),
        req.district.strip(), req.season.value,
    )
    _validate(crop, state, district)
    return PredictionResponse(predicted_price_per_quintal=_predict(crop, state, district, season))


@router.post("/predict/batch")
def predict_batch(requests: list[PredictionRequest]):
    """Predict prices for up to 50 combinations at once."""
    if len(requests) > 50:
        raise HTTPException(status_code=400, detail="Max 50 items per batch.")
    results = []
    for req in requests:
        crop, state, district, season = (
            req.crop.strip(), req.state.strip(),
            req.district.strip(), req.season.value,
        )
        try:
            _validate(crop, state, district)
            price = _predict(crop, state, district, season)
            results.append({
                "crop": crop, "state": state, "district": district,
                "season": season, "predicted_price_per_quintal": price, "currency": "INR",
            })
        except HTTPException as e:
            results.append({"error": str(e.detail), "crop": crop})
    return {"predictions": results, "count": len(results)}


@router.get("/options")
def all_options():
    """
    Returns all valid input values in one call.
    Call this once on app load to populate crop and state dropdowns.
    Seasons are fixed (Kharif / Rabi / Zaid) — no need to call again.
    """
    return {
        "crops":   _meta.get("crops", []),
        "states":  sorted(STATE_DISTRICTS.keys()),
        "seasons": [
            {"name": "Kharif", "months": "June–November",  "description": "Monsoon crop"},
            {"name": "Rabi",   "months": "November–April", "description": "Winter crop"},
            {"name": "Zaid",   "months": "April–June",     "description": "Summer crop"},
        ],
    }


@router.get("/options/districts")
def list_districts(state: str = Query(..., description="e.g. Punjab")):
    """
    Returns all districts for a given state.
    Call this when the farmer selects a state to populate the district dropdown.
    """
    if state not in STATE_DISTRICTS:
        raise HTTPException(status_code=404, detail=f"State '{state}' not found. Valid states: /ai/options")
    return {
        "state":     state,
        "districts": STATE_DISTRICTS[state],
        "count":     len(STATE_DISTRICTS[state]),
    }