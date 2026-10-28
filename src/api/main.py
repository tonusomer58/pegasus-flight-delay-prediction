"""
src/api/main.py
---------------
Pegasus Uçuş Rötar Tespiti - FastAPI Model Servisi ve Çıkarım Motoru (Inference API).

Bu servis; eğitilmiş makine öğrenmesi modelini (LightGBM/XGBoost) belleğe yükler,
gelen uçuş parametrelerini otomatik olarak havacılık özniteliklerine dönüştürür,
rötar olasılığını (delay probability), risk derecesini (LOW/MEDIUM/HIGH) ve
operasyonel tavsiyeyi anlık olarak hesaplayarak JSON formatında sunar.
"""

import logging
import math
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List

import joblib
import numpy as np
import pandas as pd
import urllib.request
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from src.api.schemas import (
    BatchPredictionRequest,
    BatchPredictionResponse,
    FlightPredictionRequest,
    FlightPredictionResponse,
    HealthResponse,
)

# Logging konfigürasyonu
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("api")

# Dizinler ve Model Yolu
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MODEL_PATH = PROJECT_ROOT / "saved_models" / "lgbm_delay_model.joblib"
STATIC_DIR = PROJECT_ROOT / "src" / "ui" / "static"

# Global Model Deposu (Lifespan ile yönetilir)
app_state: Dict = {
    "model": None,
    "feature_names": None,
    "model_type": None,
    "model_metadata": None,
    "start_time": time.time(),
}


def load_ml_model(model_path: Path):
    """Diskten joblib ile serileştirilmiş modeli ve meta verilerini yükler."""
    if not model_path.exists():
        logger.warning("Model dosyası bulunamadı: %s", model_path)
        return None

    try:
        t0 = time.time()
        artifact = joblib.load(model_path)
        elapsed = time.time() - t0
        logger.info(
            "✓ ML Modeli belleğe yüklendi (%.3fs): Tip=%s, Öznitelikler=%d",
            elapsed,
            artifact.get("model_type", "unknown").upper(),
            len(artifact.get("feature_names", [])),
        )
        return artifact
    except Exception as e:
        logger.error("Model yüklenirken hata oluştu: %s", e)
        return None


def ensure_model_loaded():
    """Model henüz belleğe alınmamışsa (örn. lifespan dışı test ortamlarında) yükler."""
    if app_state.get("model") is None:
        artifact = load_ml_model(MODEL_PATH)
        if artifact:
            app_state["model"] = artifact.get("model")
            app_state["feature_names"] = artifact.get("feature_names")
            app_state["model_type"] = artifact.get("model_type", "lgbm")
            app_state["model_metadata"] = artifact


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Uygulama yaşam döngüsü yöneticisi: Başlangıçta modeli belleğe yükler."""
    logger.info("FastAPI Uçuş Rötar Tespiti Servisi başlatılıyor...")
    app_state["start_time"] = time.time()
    ensure_model_loaded()

    yield

    logger.info("FastAPI Uçuş Rötar Tespiti Servisi kapatılıyor...")
    app_state.clear()


# FastAPI Uygulama Örneği
app = FastAPI(
    title="Pegasus Uçuş Rötar Tespiti API",
    description=(
        "Pegasus Hava Taşımacılığı için geliştirilmiş, yüksek performanslı "
        "makine öğrenmesi destekli kalkış gecikmesi tahmin ve operasyonel risk değerlendirme REST servisi."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware (Her kökenden erişim izni)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def transform_features(req: FlightPredictionRequest) -> Dict[str, float]:
    """
    API katmanında ham girdilerden havacılık alanına özgü döngüsel ve slot özniteliklerini üretir:
    - dep_hour_sin, dep_hour_cos: 24 saatlik döngüsel saat bileşenleri
    - day_sin, day_cos: 7 günlük döngüsel hafta bileşenleri
    - is_weekend: Cumartesi (6) veya Pazar (7) ise 1, aksi halde 0
    - is_peak_hour: Sabah (07-09) veya Akşam (17-20) pik slotları ise 1, aksi halde 0
    """
    dep_hour_sin = math.sin(2.0 * math.pi * req.dep_hour / 24.0)
    dep_hour_cos = math.cos(2.0 * math.pi * req.dep_hour / 24.0)
    day_sin = math.sin(2.0 * math.pi * req.day_of_week / 7.0)
    day_cos = math.cos(2.0 * math.pi * req.day_of_week / 7.0)
    is_weekend = 1.0 if req.day_of_week in [6, 7] else 0.0
    is_peak_hour = 1.0 if req.dep_hour in [7, 8, 9, 17, 18, 19, 20] else 0.0

    return {
        "dep_hour_sin": round(dep_hour_sin, 6),
        "dep_hour_cos": round(dep_hour_cos, 6),
        "day_sin": round(day_sin, 6),
        "day_cos": round(day_cos, 6),
        "is_weekend": is_weekend,
        "is_peak_hour": is_peak_hour,
        "distance": float(req.distance),
        "origin_hourly_congest": float(req.origin_hourly_congest),
        "origin_delay_rate": float(req.origin_delay_rate),
        "carrier_delay_rate": float(req.carrier_delay_rate),
    }


def determine_risk_and_action(prob: float):
    """
    Rötar olasılığına göre risk seviyesini ve operasyonel aksiyon tavsiyesini belirler:
    - P < 0.35: LOW
    - 0.35 <= P < 0.65: MEDIUM
    - P >= 0.65: HIGH
    """
    if prob >= 0.65:
        risk_level = "HIGH"
        action = "Kritik rötar riski: Yer hizmetleri ve slot revizyonu planlayın."
    elif prob >= 0.35:
        risk_level = "MEDIUM"
        action = "Orta düzey rötar riski: Yolcu biniş ve bagaj operasyonlarını yakın takip edin."
    else:
        risk_level = "LOW"
        action = "Düşük rötar riski: Standart operasyonel akış uygulanabilir."

    return risk_level, action


@app.get("/api/info", tags=["Genel"])
async def root():
    """Servis karşılama ve temel durum bilgisi."""
    return {
        "service": "Pegasus Flight Delay Prediction API",
        "version": "1.0.0",
        "status": "online",
        "docs_url": "/docs",
        "health_check": "/health",
        "predict_endpoint": "/predict",
    }


@app.get("/health", response_model=HealthResponse, tags=["Sistem"])
async def health_check():
    """Servis ve ML modelinin sağlık durumunu kontrol eder."""
    ensure_model_loaded()
    model_loaded = app_state.get("model") is not None
    uptime = time.time() - app_state.get("start_time", time.time())

    return HealthResponse(
        status="healthy" if model_loaded else "degraded",
        model_loaded=model_loaded,
        model_type=app_state.get("model_type"),
        features_count=len(app_state.get("feature_names", [])) if model_loaded else 0,
        feature_names=app_state.get("feature_names"),
        uptime_seconds=round(uptime, 2),
    )


@app.post(
    "/predict",
    response_model=FlightPredictionResponse,
    status_code=status.HTTP_200_OK,
    tags=["Tahmin"],
)
async def predict_flight_delay(request: FlightPredictionRequest):
    """
    Tek bir uçuş için rötar olasılığını ve risk değerlendirmesini hesaplar.
    """
    ensure_model_loaded()
    model = app_state.get("model")
    feature_names = app_state.get("feature_names")

    if not model or not feature_names:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Tahmin modeli henüz belleğe yüklenmedi veya hazır değil.",
        )

    # 1. API katmanında anlık özellik dönüşümü
    feat_dict = transform_features(request)

    # 2. Modele girecek öznitelik DataFrame'ini sütun isimleriyle oluşturma
    try:
        input_row = [feat_dict[col] for col in feature_names]
        input_df = pd.DataFrame([input_row], columns=feature_names)

        # 3. Model çıkarımı (Inference)
        prob_delay = float(model.predict_proba(input_df)[0, 1])
        prob_delay = round(prob_delay, 4)
        is_delayed = bool(prob_delay >= 0.50)

        # 4. Risk ve Operasyonel Aksiyon
        risk_level, recommended_action = determine_risk_and_action(prob_delay)

        return FlightPredictionResponse(
            is_delayed=is_delayed,
            delay_probability=prob_delay,
            risk_level=risk_level,
            recommended_action=recommended_action,
            flight_number=request.flight_number,
            origin=request.origin,
            dest=request.dest,
            processed_features=feat_dict,
        )

    except Exception as e:
        logger.error("Tahmin sırasında beklenmeyen hata: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Çıkarım sırasında hata oluştu: {str(e)}",
        )


@app.post(
    "/predict/batch",
    response_model=BatchPredictionResponse,
    status_code=status.HTTP_200_OK,
    tags=["Tahmin"],
)
async def predict_batch_flights(request: BatchPredictionRequest):
    """
    Birden fazla uçuş için toplu (batch) rötar tahmini gerçekleştirir.
    """
    ensure_model_loaded()
    model = app_state.get("model")
    feature_names = app_state.get("feature_names")

    if not model or not feature_names:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Tahmin modeli henüz belleğe yüklenmedi veya hazır değil.",
        )

    if not request.flights:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tahmin için en az bir uçuş kaydı gönderilmelidir.",
        )

    try:
        feature_matrices = []
        feat_dicts = []

        for flight in request.flights:
            f_dict = transform_features(flight)
            feat_dicts.append(f_dict)
            feature_matrices.append([f_dict[col] for col in feature_names])

        X_df = pd.DataFrame(feature_matrices, columns=feature_names)
        probs = model.predict_proba(X_df)[:, 1]

        predictions: List[FlightPredictionResponse] = []
        delayed_count = 0
        high_risk_count = 0

        for idx, (flight, prob, f_dict) in enumerate(zip(request.flights, probs, feat_dicts)):
            prob_delay = round(float(prob), 4)
            is_delayed = bool(prob_delay >= 0.50)
            risk_level, action = determine_risk_and_action(prob_delay)

            if is_delayed:
                delayed_count += 1
            if risk_level == "HIGH":
                high_risk_count += 1

            predictions.append(
                FlightPredictionResponse(
                    is_delayed=is_delayed,
                    delay_probability=prob_delay,
                    risk_level=risk_level,
                    recommended_action=action,
                    flight_number=flight.flight_number,
                    origin=flight.origin,
                    dest=flight.dest,
                    processed_features=f_dict,
                )
            )

        return BatchPredictionResponse(
            total_flights=len(predictions),
            delayed_flights_count=delayed_count,
            high_risk_count=high_risk_count,
            predictions=predictions,
        )

    except Exception as e:
        logger.error("Toplu tahmin sırasında beklenmeyen hata: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Toplu tahmin hatası: {str(e)}",
        )


# Pegasus Async Widget Servisi (405 engelleme ve temiz yanıt)
@app.post("/widget-service/get-async-widget")
@app.get("/widget-service/get-async-widget")
async def get_async_widget():
    return Response(content="", media_type="text/html")


@app.get("/apint/BestDeals/GetCitiesForBestDeals")
async def get_best_deals_cities():
    return JSONResponse(content={"cities": []})


@app.get("/apint/pm/dep/{lang}")
@app.get("/apint/pm/dep/{lang}/{city}")
async def get_pm_dep(lang: str, city: str = ""):
    return JSONResponse(content={"list": []})


@app.post("/post/header/announcement")
@app.get("/post/header/announcement")
async def get_announcement():
    return JSONResponse(content={"announcements": []})


# Dinamik Varlık (Asset/File) Yerel Sunucu ve Canlı Önbellek Fallback Yönlendiricileri
@app.get("/assets/{asset_path:path}")
async def serve_or_proxy_asset(asset_path: str):
    local_path = STATIC_DIR / "assets" / asset_path
    if local_path.is_file():
        return FileResponse(str(local_path))
    # Canlı Pegasus sunucusundan indir ve yerel olarak önbelleğe al
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.flypgs.com/"}
    for base_url in ["https://www.flypgs.com/assets/", "https://cdnp.flypgs.com/assets/"]:
        try:
            req = urllib.request.Request(base_url + asset_path, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    data = resp.read()
                    local_path.parent.mkdir(parents=True, exist_ok=True)
                    local_path.write_bytes(data)
                    ct = resp.headers.get("Content-Type", "application/octet-stream")
                    return Response(content=data, media_type=ct)
        except Exception:
            continue
    raise HTTPException(status_code=404, detail="Asset not found")


@app.get("/files/{file_path:path}")
async def serve_or_proxy_file(file_path: str):
    local_path = STATIC_DIR / "files" / file_path
    if local_path.is_file():
        return FileResponse(str(local_path))
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.flypgs.com/"}
    for base_url in ["https://cdnp.flypgs.com/files/", "https://www.flypgs.com/files/"]:
        try:
            req = urllib.request.Request(base_url + file_path, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    data = resp.read()
                    local_path.parent.mkdir(parents=True, exist_ok=True)
                    local_path.write_bytes(data)
                    ct = resp.headers.get("Content-Type", "application/octet-stream")
                    return Response(content=data, media_type=ct)
        except Exception:
            continue
    raise HTTPException(status_code=404, detail="File not found")


# Static UI Montajı (Pegasus Web Arayüzü / flypgs.com)
if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

