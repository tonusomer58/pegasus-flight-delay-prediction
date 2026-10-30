"""
src/api/schemas.py
------------------
Pegasus Uçuş Rötar Tespiti API - Pydantic Veri Doğrulama ve Yanıt Şemaları.
"""

from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class FlightPredictionRequest(BaseModel):
    """Tekil bir uçuş için rötar tahmin girdi şeması."""

    dep_hour: int = Field(
        ...,
        ge=0,
        le=23,
        description="Planlanan kalkış saati (0 - 23)",
        examples=[18],
    )
    day_of_week: int = Field(
        ...,
        ge=1,
        le=7,
        description="Haftanın günü (1=Pazartesi, 2=Salı, ..., 7=Pazar)",
        examples=[4],
    )
    distance: float = Field(
        ...,
        gt=0.0,
        description="Mil cinsinden rota uçuş mesafesi",
        examples=[550.0],
    )
    origin_hourly_congest: float = Field(
        ...,
        ge=0.0,
        description="Aynı kalkış havalimanında ve aynı saat diliminde planlanan toplam kalkış sayısı",
        examples=[35],
    )
    origin_delay_rate: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Kalkış meydanının tarihsel ortalama rötar oranı (0.00 - 1.00)",
        examples=[0.2286],
    )
    carrier_delay_rate: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Havayolu şirketinin tarihsel ortalama rötar oranı (0.00 - 1.00)",
        examples=[0.1845],
    )

    # İsteğe bağlı operasyonel meta veriler
    flight_number: Optional[str] = Field(
        None,
        description="İsteğe bağlı uçuş kodu / sefer numarası",
        examples=["PC2024"],
    )
    origin: Optional[str] = Field(
        None,
        description="İsteğe bağlı kalkış meydanı IATA kodu (3 karakter)",
        examples=["SAW"],
    )
    dest: Optional[str] = Field(
        None,
        description="İsteğe bağlı varış meydanı IATA kodu (3 karakter)",
        examples=["ADB"],
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "flight_number": "PC2024",
                "origin": "SAW",
                "dest": "ADB",
                "dep_hour": 18,
                "day_of_week": 4,
                "distance": 220.0,
                "origin_hourly_congest": 42,
                "origin_delay_rate": 0.22,
                "carrier_delay_rate": 0.17,
            }
        }
    }


class FlightPredictionResponse(BaseModel):
    """Tekil bir uçuş için çoklu regresyon, kuantil güven aralığı ve kök sebep yanıt şeması."""

    is_delayed: bool = Field(
        ...,
        description="Tahmin edilen rötar durumu (True: >=15 dk gecikmeli veya P >= 0.50, False: Zamanında)",
    )
    delay_probability: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="0.00 ile 1.00 arasında kalibre edilmiş rötar olasılığı skoru",
    )
    risk_level: Literal["LOW", "MEDIUM", "HIGH"] = Field(
        ...,
        description="Operasyonel risk derecesi (LOW: P < 0.35, MEDIUM: 0.35 <= P < 0.65, HIGH: P >= 0.65)",
    )
    recommended_action: str = Field(
        ...,
        description="Havayolu operasyon merkezine (OCC) yönelik eyleme dönüştürülebilir tavsiye",
    )

    # Kuantil Regresyon & Ensemble Dakika Tahmin Alanları
    delay_min_lower: int = Field(
        ...,
        ge=0,
        description="Kuantil Regresyon (alpha=0.15) ile tahmin edilen alt gecikme sınırı (dakika)",
        examples=[24],
    )
    delay_min_upper: int = Field(
        ...,
        ge=0,
        description="Kuantil Regresyon (alpha=0.85) ile tahmin edilen üst gecikme sınırı (dakika)",
        examples=[31],
    )
    expected_delay_min: int = Field(
        ...,
        ge=0,
        description="Ensemble + Medyan modelleri ile hesaplanan nokta atışı beklenen gecikme süresi (dakika)",
        examples=[27],
    )
    delay_display_range: str = Field(
        ...,
        description="Kullanıcı arayüzü için dar güven aralığı etiketi (örn. '+24 - 31 dk' veya '0 - 8 dk')",
        examples=["+24 - 31 dk"],
    )
    primary_reasons: List[str] = Field(
        default_factory=list,
        description="TreeSHAP (pred_contrib=True) tabanlı en etkili operasyonel rötar kök sebepleri",
        examples=[
            [
                "Günün ilerleyen saatlerindeki zincirleme rotasyon (Turnaround Cascade) etkisi (%46 etki)",
                "Kalkış meydanı saatlik slot ve pist yoğunluğu (%32 etki)",
            ]
        ],
    )

    # Meta veriler ve girdi yansıması
    flight_number: Optional[str] = Field(None, description="Uçuş kodu")
    origin: Optional[str] = Field(None, description="Kalkış meydanı")
    dest: Optional[str] = Field(None, description="Varış meydanı")
    processed_features: Optional[Dict[str, float]] = Field(
        None,
        description="API katmanında otomatik dönüştürülen sayısal öznitelikler",
    )
    prediction_timestamp: datetime = Field(
        default_factory=datetime.now,
        description="Tahminin üretildiği UTC/yerel zaman damgası",
    )


class BatchPredictionRequest(BaseModel):
    """Çoklu uçuş tahmin istek şeması."""

    flights: List[FlightPredictionRequest] = Field(
        ...,
        description="Tahmin yapılacak uçuş listesi",
    )


class BatchPredictionResponse(BaseModel):
    """Çoklu uçuş tahmin sonuç şeması."""

    total_flights: int = Field(..., description="İşlenen toplam uçuş sayısı")
    delayed_flights_count: int = Field(..., description="Rötarlı tahmin edilen uçuş sayısı")
    high_risk_count: int = Field(..., description="Yüksek riskli uçuş sayısı")
    predictions: List[FlightPredictionResponse] = Field(
        ...,
        description="Uçuş tahmin sonuç listesi",
    )


class HealthResponse(BaseModel):
    """API ve model sağlık kontrolü yanıt şeması."""

    status: str = Field(..., description="Servis çalışma durumu ('healthy', 'degraded')")
    model_loaded: bool = Field(..., description="ML modelinin bellekte hazır olup olmadığı")
    model_type: Optional[str] = Field(None, description="Yüklenen model türü (örn. ENSEMBLE_QUANTILE_SHAP)")
    features_count: Optional[int] = Field(None, description="Beklenen öznitelik sayısı")
    feature_names: Optional[List[str]] = Field(None, description="Modele giren öznitelik listesi")
    uptime_seconds: float = Field(..., description="API servisinin ayakta kalma süresi (saniye)")
    timestamp: datetime = Field(default_factory=datetime.now, description="Kontrol zaman damgası")
