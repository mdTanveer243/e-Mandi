import sys
sys.stdout.reconfigure(line_buffering=True)
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import predict, best_time, recommend

app = FastAPI(
    title="E-Mandi AI API",
    description="""
Intelligence layer for the E-Mandi Agricultural Marketplace.

Three services, one deployment:
- **Price prediction** — XGBoost model, predicts ₹/quintal for a crop
- **Best time to sell** — seasonal peak analytics per crop + state
- **Crop recommendation** — ranks crops by expected price for a state + season
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(predict.router,   prefix="/ai", tags=["Price Prediction"])
app.include_router(best_time.router, prefix="/ai", tags=["Best Time to Sell"])
app.include_router(recommend.router, prefix="/ai", tags=["Crop Recommendation"])


@app.get("/", tags=["Health"])
def root():
    return {
        "status":  "ok",
        "service": "E-Mandi AI API",
        "version": "1.0.0",
        "endpoints": {
            "price_prediction":    "POST /ai/predict",
            "batch_prediction":    "POST /ai/predict/batch",
            "best_time_to_sell":   "GET  /ai/best-time-to-sell/summary",
            "crop_recommendation": "GET  /ai/recommend-crops/summary",
            "options":             "GET  /ai/options",
            "districts":           "GET  /ai/options/districts?state=Punjab",
            "docs":                "/docs",
        },
    }