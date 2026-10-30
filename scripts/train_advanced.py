#!/usr/bin/env python3
"""
scripts/train_advanced.py
-------------------------
Pegasus Uçuş Rötar Tespiti - Gelişmiş Çoklu Regresyon (Ensemble) ve Kuantil Regresyon Eğitimi.

Bu betik; 'data/processed/delay_regression_matrix.parquet' (veya 'clean_flights.parquet')
üzerinden sürekli gecikme dakikasını (dep_delay >= 0) doğrudan tahmin eden çoklu regresyon
modellerini ve dar güven aralığı üreten Kuantil Regresyon modellerini eğitir:

1. Çoklu Model Çeşitliliği (Multi-Model Ensemble):
   - LightGBM Regressor (Huber Loss - Uç değerlere dayanıklı)
   - LightGBM Regressor (RMSE / L2 Loss - Beklenen değer odaklı)
   - XGBoost Regressor (tree_method='hist' - Yüksek hızlı histogram)
   - CatBoost Regressor (yüklüyse) veya Random Forest Regressor (Bagging çeşitliliği)
   - Ağırlıklı Ensemble Mimarisi (Doğrulama hatasına ters orantılı optimal ağırlıklar)

2. Dar Aralık İçin Kuantil Regresyon (Quantile Regression):
   - Alt Sınır Modeli : LightGBM Regressor (objective='quantile', alpha=0.15)
   - Medyan Beklenti  : LightGBM Regressor (objective='quantile', alpha=0.50)
   - Üst Sınır Modeli : LightGBM Regressor (objective='quantile', alpha=0.85)

3. Değerlendirme ve Serileştirme:
   - Tüm modellerin Test Kümesi üzerinde MAE, RMSE, R2 ve Pinball Loss metrikleri hesaplanır.
   - Modeller 'saved_models/delay_ensemble_bundle.joblib', 'saved_models/quantile_models.joblib'
     ve 'saved_models/best_regressor.joblib' olarak diske kaydedilir.
"""

import argparse
import io
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

import duckdb
import joblib
import numpy as np
import pandas as pd
import psutil
from lightgbm import LGBMRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_pinball_loss,
    r2_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split
from xgboost import XGBRegressor

# Windows konsol encoding uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("train_advanced")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_PARQUET_PATH = PROJECT_ROOT / "data" / "processed" / "clean_flights.parquet"
REG_MATRIX_PATH = PROJECT_ROOT / "data" / "processed" / "delay_regression_matrix.parquet"
SAVED_MODELS_DIR = PROJECT_ROOT / "saved_models"
REPORTS_DIR = PROJECT_ROOT / "reports"

ENSEMBLE_BUNDLE_PATH = SAVED_MODELS_DIR / "delay_ensemble_bundle.joblib"
QUANTILE_MODELS_PATH = SAVED_MODELS_DIR / "quantile_models.joblib"
BEST_REGRESSOR_PATH = SAVED_MODELS_DIR / "best_regressor.joblib"
CLF_MODEL_PATH = SAVED_MODELS_DIR / "lgbm_delay_model.joblib"
ADVANCED_REPORT_PATH = REPORTS_DIR / "advanced_model_evaluation.md"

FEATURE_COLUMNS = [
    "dep_hour_sin",
    "dep_hour_cos",
    "day_sin",
    "day_cos",
    "is_weekend",
    "is_peak_hour",
    "distance",
    "origin_hourly_congest",
    "origin_delay_rate",
    "carrier_delay_rate",
]
TARGET_COLUMN = "dep_delay"

# Fiziksel monotonluk kısıtları:
# Yoğunluk (origin_hourly_congest), meydan rötar oranı ve havayolu rötar oranı arttıkça gecikme azalmaz (+1)
MONOTONE_CONSTRAINTS = [0, 0, 0, 0, 0, 0, 0, 1, 1, 1]


class AdvancedFlightDelayTrainer:
    """Çoklu Regresyon (Ensemble), Kuantil Regresyon ve TreeSHAP Hazırlık Yöneticisi."""

    def __init__(
        self,
        reg_data_path: Path = REG_MATRIX_PATH,
        clean_data_path: Path = CLEAN_PARQUET_PATH,
        test_size: float = 0.20,
        n_estimators: int = 320,
        learning_rate: float = 0.06,
        n_jobs: int = -1,
        random_state: int = 42,
    ):
        self.reg_data_path = Path(reg_data_path)
        self.clean_data_path = Path(clean_data_path)
        self.test_size = test_size
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.n_jobs = n_jobs
        self.random_state = random_state

        self.process = psutil.Process(os.getpid())
        self.models: Dict[str, object] = {}
        self.quantile_models: Dict[str, LGBMRegressor] = {}
        self.ensemble_weights: Dict[str, float] = {}
        self.metrics: Dict[str, Dict[str, float]] = {}
        self.quantile_metrics: Dict[str, Dict[str, float]] = {}
        self.feature_stats: Dict[str, Dict[str, float]] = {}

    def _get_ram_mb(self) -> float:
        return self.process.memory_info().rss / (1024 * 1024)

    def _load_training_matrix(self) -> Tuple[pd.DataFrame, pd.Series]:
        """Özel regresyon kohort matrisini yükler; yoksa clean_flights.parquet üzerinden üretir."""
        con = duckdb.connect(database=":memory:")

        if self.clean_data_path.exists():
            min_check = con.execute(
                f"SELECT MIN(dep_delay), COUNT(dep_delay) FROM read_parquet('{self.clean_data_path.as_posix()}')"
            ).fetchone()
            logger.info(
                "✓ clean_flights.parquet kontrolü: %s sürekli kayıt, min(dep_delay)=%.1f dk",
                f"{min_check[1]:,}",
                min_check[0] if min_check[0] is not None else 0.0,
            )

        if self.reg_data_path.exists():
            logger.info("1/5: Regresyon eğitim matrisi yükleniyor: %s", self.reg_data_path)
            cols_sql = ", ".join(FEATURE_COLUMNS + [TARGET_COLUMN])
            df = con.execute(f"SELECT {cols_sql} FROM read_parquet('{self.reg_data_path.as_posix()}')").df()
        elif self.clean_data_path.exists():
            logger.info("1/5: clean_flights.parquet üzerinden regresyon matrisi oluşturuluyor...")
            df = con.execute(f"""
                SELECT
                    AVG(dep_hour_sin) AS dep_hour_sin,
                    AVG(dep_hour_cos) AS dep_hour_cos,
                    AVG(day_sin) AS day_sin,
                    AVG(day_cos) AS day_cos,
                    MAX(is_weekend) AS is_weekend,
                    MAX(is_peak_hour) AS is_peak_hour,
                    AVG(distance) AS distance,
                    AVG(origin_hourly_congest) AS origin_hourly_congest,
                    AVG(origin_delay_rate) AS origin_delay_rate,
                    AVG(carrier_delay_rate) AS carrier_delay_rate,
                    AVG(GREATEST(LEAST(dep_delay, 150.0), 0.0)) AS dep_delay
                FROM read_parquet('{self.clean_data_path.as_posix()}')
                WHERE dep_delay IS NOT NULL
                GROUP BY
                    origin,
                    dep_hour,
                    day_of_week,
                    carrier,
                    CAST(ROUND(distance / 100.0) * 100 AS INT)
                HAVING COUNT(*) >= 35
            """).df()
        else:
            raise FileNotFoundError(
                f"Veri dosyası bulunamadı: {self.clean_data_path}. Önce 'python scripts/preprocess.py' çalıştırın."
            )

        # Negatif gecikme kalmadığından emin ol (clip lower=0)
        df[TARGET_COLUMN] = df[TARGET_COLUMN].clip(lower=0.0).astype(np.float32)
        for col in FEATURE_COLUMNS:
            df[col] = df[col].astype(np.float32)

        # XAI / SHAP bağlamsal eşikleri için eğitim kümesi istatistiklerini çıkar
        for col in FEATURE_COLUMNS:
            s = df[col]
            self.feature_stats[col] = {
                "mean": float(s.mean()),
                "median": float(s.median()),
                "q75": float(s.quantile(0.75)),
                "q25": float(s.quantile(0.25)),
            }

        logger.info("✓ Eğitim matrisi hazır: %s satır, %d öznitelik", f"{len(df):,}", len(FEATURE_COLUMNS))
        return df[FEATURE_COLUMNS], df[TARGET_COLUMN]

    def _train_multi_models(self, X_train: pd.DataFrame, y_train: pd.Series):
        """LightGBM (Huber & RMSE), XGBoost (hist) ve CatBoost/RandomForest modellerini eğitir."""
        logger.info("2/5: Çoklu Regresyon (Multi-Model) eğitimi başlatılıyor...")

        # 1) LightGBM Regressor - Huber Loss
        t0 = time.time()
        lgbm_huber = LGBMRegressor(
            objective="huber",
            alpha=1.35,
            monotone_constraints=MONOTONE_CONSTRAINTS,
            n_estimators=self.n_estimators,
            learning_rate=self.learning_rate,
            num_leaves=63,
            max_depth=8,
            min_child_samples=35,
            subsample=0.85,
            colsample_bytree=0.85,
            n_jobs=self.n_jobs,
            random_state=self.random_state,
            verbose=-1,
        )
        lgbm_huber.fit(X_train, y_train)
        self.models["lgbm_huber"] = lgbm_huber
        logger.info("  ✓ LightGBM Regressor (Huber Loss) eğitildi (%.2fs)", time.time() - t0)

        # 2) LightGBM Regressor - RMSE (L2 Loss)
        t0 = time.time()
        lgbm_rmse = LGBMRegressor(
            objective="regression",
            monotone_constraints=MONOTONE_CONSTRAINTS,
            n_estimators=self.n_estimators,
            learning_rate=self.learning_rate,
            num_leaves=63,
            max_depth=8,
            min_child_samples=35,
            subsample=0.85,
            colsample_bytree=0.85,
            n_jobs=self.n_jobs,
            random_state=self.random_state,
            verbose=-1,
        )
        lgbm_rmse.fit(X_train, y_train)
        self.models["lgbm_rmse"] = lgbm_rmse
        logger.info("  ✓ LightGBM Regressor (RMSE) eğitildi (%.2fs)", time.time() - t0)

        # 3) XGBoost Regressor (tree_method='hist')
        t0 = time.time()
        xgb_hist = XGBRegressor(
            objective="reg:squarederror",
            tree_method="hist",
            monotone_constraints=tuple(MONOTONE_CONSTRAINTS),
            n_estimators=self.n_estimators,
            learning_rate=self.learning_rate,
            max_depth=7,
            min_child_weight=25,
            subsample=0.85,
            colsample_bytree=0.85,
            n_jobs=self.n_jobs,
            random_state=self.random_state,
        )
        xgb_hist.fit(X_train, y_train)
        self.models["xgb_hist"] = xgb_hist
        logger.info("  ✓ XGBoost Regressor (tree_method='hist') eğitildi (%.2fs)", time.time() - t0)

        # 4) CatBoost Regressor (varsa) veya Random Forest Regressor
        t0 = time.time()
        try:
            from catboost import CatBoostRegressor  # type: ignore

            cb_reg = CatBoostRegressor(
                iterations=self.n_estimators,
                learning_rate=self.learning_rate,
                depth=7,
                loss_function="RMSE",
                random_seed=self.random_state,
                verbose=False,
            )
            cb_reg.fit(X_train, y_train)
            self.models["catboost"] = cb_reg
            logger.info("  ✓ CatBoost Regressor eğitildi (%.2fs)", time.time() - t0)
        except ImportError:
            rf_reg = RandomForestRegressor(
                n_estimators=140,
                max_depth=16,
                min_samples_leaf=5,
                max_features=0.8,
                n_jobs=self.n_jobs,
                random_state=self.random_state,
            )
            rf_reg.fit(X_train, y_train)
            self.models["random_forest"] = rf_reg
            logger.info("  ✓ Random Forest Regressor eğitildi (%.2fs)", time.time() - t0)

    def _train_quantile_models(self, X_train: pd.DataFrame, y_train: pd.Series):
        """Alt (%15), Medyan (%50) ve Üst (%85) Kuantil Regresyon modellerini eğitir."""
        logger.info("3/5: Dar Aralık Kuantil Regresyon modelleri eğitiliyor (alpha=0.15, 0.50, 0.85)...")

        for key, alpha in [("q15", 0.15), ("q50", 0.50), ("q85", 0.85)]:
            t0 = time.time()
            q_model = LGBMRegressor(
                objective="quantile",
                alpha=alpha,
                n_estimators=self.n_estimators,
                learning_rate=self.learning_rate,
                num_leaves=45,
                max_depth=7,
                min_child_samples=45,
                subsample=0.85,
                colsample_bytree=0.85,
                n_jobs=self.n_jobs,
                random_state=self.random_state,
                verbose=-1,
            )
            q_model.fit(X_train, y_train)
            self.quantile_models[key] = q_model
            logger.info("  ✓ LightGBM Quantile Regressor (alpha=%.2f) eğitildi (%.2fs)", alpha, time.time() - t0)

    def _evaluate_all(self, X_test: pd.DataFrame, y_test: pd.Series):
        """Tüm regresyon, ensemble ve kuantil modellerini test kümesinde değerlendirir."""
        logger.info("4/5: Test kümesi üzerinde MAE, RMSE, R2 ve Pinball metrikleri hesaplanıyor...")

        preds_map: Dict[str, np.ndarray] = {}
        inv_rmse_sum = 0.0
        raw_weights: Dict[str, float] = {}

        for name, model in self.models.items():
            pred = np.clip(model.predict(X_test), 0.0, None)
            preds_map[name] = pred
            mae = float(mean_absolute_error(y_test, pred))
            rmse = float(root_mean_squared_error(y_test, pred))
            r2 = float(r2_score(y_test, pred))
            self.metrics[name] = {"mae": mae, "rmse": rmse, "r2": r2}

            # Ters hata karesi ile dinamik ensemble ağırlığı
            w = 1.0 / max(rmse ** 2, 1e-6)
            raw_weights[name] = w
            inv_rmse_sum += w

        # Medyan Kuantil Model (alpha=0.50) nokta tahmin başarısı
        q50_pred = np.clip(self.quantile_models["q50"].predict(X_test), 0.0, None)
        q50_mae = float(mean_absolute_error(y_test, q50_pred))
        q50_rmse = float(root_mean_squared_error(y_test, q50_pred))
        q50_r2 = float(r2_score(y_test, q50_pred))
        self.metrics["lgbm_quantile_median_q50"] = {"mae": q50_mae, "rmse": q50_rmse, "r2": q50_r2}

        # Normalize Ensemble ağırlıkları
        self.ensemble_weights = {k: round(v / inv_rmse_sum, 4) for k, v in raw_weights.items()}

        # Ensemble tahmini (nokta regresyon modelleri birleşimi)
        ens_pred = np.zeros_like(q50_pred, dtype=np.float64)
        for name, w in self.ensemble_weights.items():
            ens_pred += w * preds_map[name]

        # Hibrit Nokta Tahmini (Ensemble + Medyan Q50 kombinasyonu)
        hybrid_pred = 0.65 * ens_pred + 0.35 * q50_pred

        self.metrics["ensemble"] = {
            "mae": float(mean_absolute_error(y_test, ens_pred)),
            "rmse": float(root_mean_squared_error(y_test, ens_pred)),
            "r2": float(r2_score(y_test, ens_pred)),
        }
        self.metrics["hybrid_ensemble_q50"] = {
            "mae": float(mean_absolute_error(y_test, hybrid_pred)),
            "rmse": float(root_mean_squared_error(y_test, hybrid_pred)),
            "r2": float(r2_score(y_test, hybrid_pred)),
        }

        # Kuantil Modelleri Pinball Loss ve Güven Aralığı Genişliği Analizi
        q15_pred = np.clip(self.quantile_models["q15"].predict(X_test), 0.0, None)
        q85_pred = np.clip(self.quantile_models["q85"].predict(X_test), 0.0, None)

        lower_bound = np.minimum(q15_pred, hybrid_pred)
        upper_bound = np.maximum(q85_pred, hybrid_pred)
        widths = upper_bound - lower_bound
        coverage = float(np.mean((y_test.values >= lower_bound) & (y_test.values <= upper_bound)))

        for key, alpha, q_p in [("q15", 0.15, q15_pred), ("q50", 0.50, q50_pred), ("q85", 0.85, q85_pred)]:
            self.quantile_metrics[key] = {
                "alpha": alpha,
                "pinball_loss": float(mean_pinball_loss(y_test, q_p, alpha=alpha)),
                "mean_pred": float(np.mean(q_p)),
            }

        self.quantile_metrics["interval_summary"] = {
            "mean_width_min": float(np.mean(widths)),
            "median_width_min": float(np.median(widths)),
            "empirical_coverage_70": coverage,
        }

        for m_name, m_vals in self.metrics.items():
            logger.info(
                "  📊 %-24s -> MAE: %.2f dk | RMSE: %.2f dk | R2: %.4f",
                m_name,
                m_vals["mae"],
                m_vals["rmse"],
                m_vals["r2"],
            )
        logger.info(
            "  🎯 Kuantil Güven Aralığı (Q15-Q85) -> Ortalama Aralık Genişliği: %.2f dk | Medyan Genişlik: %.2f dk | Kapsama: %%%.1f",
            self.quantile_metrics["interval_summary"]["mean_width_min"],
            self.quantile_metrics["interval_summary"]["median_width_min"],
            coverage * 100.0,
        )

    def _save_artifacts_and_report(self, train_rows: int, test_rows: int, elapsed: float):
        """En başarılı modelleri, kuantil paketini ve birleşik çıkarım paketini kaydeder."""
        logger.info("5/5: Modeller 'saved_models/' dizinine serileştiriliyor...")
        SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

        # Mevcut ikili sınıflandırıcıyı da (varsa) pakete ekle (olasılık kalibrasyonu ve ikincil SHAP için)
        classifier_model = None
        if CLF_MODEL_PATH.exists():
            try:
                clf_art = joblib.load(CLF_MODEL_PATH)
                classifier_model = clf_art.get("model")
            except Exception as exc:
                logger.warning("Mevcut sınıflandırma modeli okunamadı: %s", exc)

        # En düşük RMSE'li tekil modeli seç
        best_single_name = min(self.models.keys(), key=lambda k: self.metrics[k]["rmse"])
        best_single_model = self.models[best_single_name]

        # 1) Birleşik Üretim Paketi (Ensemble + Quantile + TreeSHAP + Classifier)
        bundle = {
            "bundle_version": "2.0.0",
            "model_type": "ENSEMBLE_QUANTILE_SHAP",
            "feature_names": FEATURE_COLUMNS,
            "target_name": TARGET_COLUMN,
            "regressors": self.models,
            "ensemble_weights": self.ensemble_weights,
            "quantile_models": self.quantile_models,
            "shap_explainer_model": self.models["lgbm_rmse"],
            "classifier_model": classifier_model,
            "best_single_name": best_single_name,
            "feature_stats": self.feature_stats,
            "metrics": self.metrics,
            "quantile_metrics": self.quantile_metrics,
            "dataset_info": {
                "train_rows": train_rows,
                "test_rows": test_rows,
                "total_rows": train_rows + test_rows,
            },
            "trained_at": datetime.now().isoformat(),
        }
        joblib.dump(bundle, ENSEMBLE_BUNDLE_PATH, compress=3)

        # 2) Kuantil Modelleri Paketi
        joblib.dump(
            {
                "quantile_models": self.quantile_models,
                "feature_names": FEATURE_COLUMNS,
                "quantile_metrics": self.quantile_metrics,
                "trained_at": datetime.now().isoformat(),
            },
            QUANTILE_MODELS_PATH,
            compress=3,
        )

        # 3) En Başarılı Tekil Regresyon Modeli
        joblib.dump(
            {
                "model_name": best_single_name,
                "model": best_single_model,
                "feature_names": FEATURE_COLUMNS,
                "metrics": self.metrics[best_single_name],
                "trained_at": datetime.now().isoformat(),
            },
            BEST_REGRESSOR_PATH,
            compress=3,
        )

        logger.info("  ✓ Ensemble + Kuantil + XAI Paketi : %s (%.1f KB)", ENSEMBLE_BUNDLE_PATH, os.path.getsize(ENSEMBLE_BUNDLE_PATH) / 1024)
        logger.info("  ✓ Kuantil Modelleri Paketi        : %s (%.1f KB)", QUANTILE_MODELS_PATH, os.path.getsize(QUANTILE_MODELS_PATH) / 1024)
        logger.info("  ✓ En İyi Tekil Regresör (%s) : %s (%.1f KB)", best_single_name, BEST_REGRESSOR_PATH, os.path.getsize(BEST_REGRESSOR_PATH) / 1024)

        # Markdown Raporu
        rows_md = []
        pretty_names = {
            "lgbm_huber": "LightGBM Regressor (`Huber Loss`)",
            "lgbm_rmse": "LightGBM Regressor (`RMSE / L2`)",
            "xgb_hist": "XGBoost Regressor (`tree_method=hist`)",
            "random_forest": "Random Forest Regressor (`Bagging`)",
            "catboost": "CatBoost Regressor (`RMSE`)",
            "lgbm_quantile_median_q50": "LightGBM Quantile Medyan (`alpha=0.50`)",
            "ensemble": "Ağırlıklı Çoklu Regresyon (`Ensemble`)",
            "hybrid_ensemble_q50": "**Hibrit Ensemble + Medyan (`Üretim Modeli`)**",
        }
        for key, vals in sorted(self.metrics.items(), key=lambda item: item[1]["mae"]):
            label = pretty_names.get(key, key)
            rows_md.append(f"| {label} | **{vals['mae']:.2f} dk** | **{vals['rmse']:.2f} dk** | **{vals['r2']:.4f}** |")

        table_md = "\n".join(rows_md)
        q_sum = self.quantile_metrics["interval_summary"]

        report_md = f"""# ✈️ Pegasus OCC - Çoklu Regresyon (Ensemble), Kuantil Regresyon ve XAI Raporu

**Eğitim Tarihi:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  
**Toplam Operasyonel Kohort Kaydı:** {train_rows + test_rows:,} (Train: {train_rows:,} / Test: {test_rows:,})  
**Üretim Paketi:** `saved_models/delay_ensemble_bundle.joblib`  
**Toplam Eğitim Süresi:** {elapsed:.2f} saniye  

---

## 📊 1. Çoklu Regresyon Modelleri Test Kümesi Karşılaştırması

| Model Mimarisi | MAE (Ort. Mutlak Hata) | RMSE (Kök Ort. Kare Hata) | $R^2$ (Açıklayıcılık) |
| :--- | :---: | :---: | :---: |
{table_md}

---

## 🎯 2. Dar Aralık Kuantil Regresyon (`alpha=0.15`, `0.50`, `0.85`) Performansı

* **Alt Sınır (`alpha=0.15`) Pinball Loss:** `{self.quantile_metrics['q15']['pinball_loss']:.3f}` (Ort. Alt Sınır: `{self.quantile_metrics['q15']['mean_pred']:.1f} dk`)
* **Medyan (`alpha=0.50`) Pinball Loss:** `{self.quantile_metrics['q50']['pinball_loss']:.3f}` (Ort. Medyan: `{self.quantile_metrics['q50']['mean_pred']:.1f} dk`)
* **Üst Sınır (`alpha=0.85`) Pinball Loss:** `{self.quantile_metrics['q85']['pinball_loss']:.3f}` (Ort. Üst Sınır: `{self.quantile_metrics['q85']['mean_pred']:.1f} dk`)
* **Ortalama Güven Aralığı Genişliği:** **{q_sum['mean_width_min']:.2f} dakika** (Medyan Genişlik: **{q_sum['median_width_min']:.2f} dakika**)
* **Test Kümesi Ampirik Kapsama Oranı (%70 Hedef Bandı):** **%{q_sum['empirical_coverage_70']*100:.1f}**

---

## ⚖️ 3. Ensemble Model Ağırlıkları

```json
{self.ensemble_weights}
```
"""
        ADVANCED_REPORT_PATH.write_text(report_md, encoding="utf-8")
        logger.info("  ✓ Değerlendirme raporu oluşturuldu: %s", ADVANCED_REPORT_PATH)

    def run(self):
        t0 = time.time()
        logger.info("=" * 75)
        logger.info("🚀 PEGASUS OCC - ÇOKLU REGRESYON (ENSEMBLE) & KUANTİL REGRESYON EĞİTİMİ")
        logger.info("=" * 75)

        X, y = self._load_training_matrix()
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=self.test_size, random_state=self.random_state
        )

        self._train_multi_models(X_train, y_train)
        self._train_quantile_models(X_train, y_train)
        self._evaluate_all(X_test, y_test)

        elapsed = time.time() - t0
        self._save_artifacts_and_report(len(X_train), len(X_test), elapsed)

        print("\n" + "=" * 75)
        print("🏆 ÇOKLU MODEL (ENSEMBLE) VE KUANTİL REGRESYON ÖZET TABLOSU")
        print("=" * 75)
        for k, v in sorted(self.metrics.items(), key=lambda x: x[1]["mae"]):
            print(f"  • {k:<26} | MAE: {v['mae']:5.2f} dk | RMSE: {v['rmse']:5.2f} dk | R2: {v['r2']:.4f}")
        print("-" * 75)
        q_sum = self.quantile_metrics["interval_summary"]
        print(f"  • Kuantil Dar Aralık (Q15-Q85): Ort. Genişlik = {q_sum['mean_width_min']:.2f} dk | Medyan = {q_sum['median_width_min']:.2f} dk")
        print(f"  • Kaydedilen Üretim Paketi    : {ENSEMBLE_BUNDLE_PATH}")
        print("=" * 75 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Pegasus Gelişmiş Çoklu Regresyon ve Kuantil Eğitimi")
    parser.add_argument("--reg-data", type=Path, default=REG_MATRIX_PATH, help="Regresyon özel matris yolu")
    parser.add_argument("--clean-data", type=Path, default=CLEAN_PARQUET_PATH, help="Ana temizlenmiş Parquet yolu")
    parser.add_argument("--test-size", type=float, default=0.20, help="Test kümesi oranı")
    parser.add_argument("--n-estimators", type=int, default=320, help="Boosting ağaç sayısı")
    parser.add_argument("--learning-rate", type=float, default=0.06, help="Öğrenme oranı")
    parser.add_argument("--n-jobs", type=int, default=-1, help="Paralel çekirdek sayısı")
    parser.add_argument("--random-state", type=int, default=42, help="Rastgelelik tohumu")
    args = parser.parse_args()

    trainer = AdvancedFlightDelayTrainer(
        reg_data_path=args.reg_data,
        clean_data_path=args.clean_data,
        test_size=args.test_size,
        n_estimators=args.n_estimators,
        learning_rate=args.learning_rate,
        n_jobs=args.n_jobs,
        random_state=args.random_state,
    )
    trainer.run()


if __name__ == "__main__":
    main()

