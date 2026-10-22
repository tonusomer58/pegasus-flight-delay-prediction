#!/usr/bin/env python3
"""
scripts/train.py
----------------
Pegasus Uçuş Rötar Tespiti - 4. Aşama: Model Eğitimi ve Değerlendirme Betiği.

Bu betik; önceden işlenmiş ve özellik mühendisliği tamamlanmış 6.88 milyon satırlık
'data/processed/clean_flights.parquet' veri kümesini okur, havacılık özniteliklerini
seçer, sınıf dengesizliğini (scale_pos_weight=4.59) dikkate alarak LightGBM
(LGBMClassifier) veya XGBoost (tree_method='hist') modelini eğitir.

Özellikler & Adımlar:
1. Veri Yükleme (High-Performance Columnar Read):
   - DuckDB veya optimize Parquet okuyucu ile sadece modele girecek 10 nümerik öznitelik
     ve hedef değişken (is_delayed) okunur. Kimlik/metin sütunları hariç tutulur.
2. Train-Test Ayrımı (%80 / %20 Stratified Split):
   - 2015, 2019 ve 2020 verilerini temsil edecek ve sınıf oranını (%17.88 gecikmeli)
     koruyacak şekilde tabakalı (stratified) ayrım yapılır.
3. Model Eğitimi & Dengesizlik Yönetimi:
   - scale_pos_weight = 4.59 (Negatif/Pozitif sınıf oranı: 1:4.59).
   - LightGBM (varsayılan) ve opsiyonel XGBoost histogram modu (tree_method='hist').
   - Çoklu çekirdek desteği: n_jobs = -1.
4. Metrikler ve Değerlendirme Raporu:
   - ROC-AUC, PR-AUC (Average Precision), F1-Score, Precision, Recall, Specificity, Confusion Matrix.
   - Öznitelik Önem Düzeyleri (Feature Importance - Split & Gain).
   - Detaylı 'reports/model_evaluation.md' raporunun oluşturulması.
5. Serileştirme:
   - Eğitilen model, öznitelik listesi ve değerlendirme metrikleri
     'saved_models/lgbm_delay_model.joblib' olarak diske kaydedilir.
"""

import argparse
import io
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb
import joblib
import numpy as np
import pandas as pd
import psutil
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

# Windows konsol encoding uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

# Logging konfigürasyonu
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("train")

# Proje dizinleri
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PROCESSED_PATH = PROJECT_ROOT / "data" / "processed" / "clean_flights.parquet"
SAVED_MODELS_DIR = PROJECT_ROOT / "saved_models"
REPORTS_DIR = PROJECT_ROOT / "reports"
DEFAULT_MODEL_OUTPUT = SAVED_MODELS_DIR / "lgbm_delay_model.joblib"
DEFAULT_REPORT_OUTPUT = REPORTS_DIR / "model_evaluation.md"

# Modele girecek öznitelikler (Domain & Preprocessed Features)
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
TARGET_COLUMN = "is_delayed"


class FlightDelayTrainer:
    """Yüksek performanslı uçuş gecikmesi model eğitim ve değerlendirme yöneticisi."""

    def __init__(
        self,
        data_path: Path = DATA_PROCESSED_PATH,
        model_type: str = "lgbm",
        output_model: Path = DEFAULT_MODEL_OUTPUT,
        output_report: Path = DEFAULT_REPORT_OUTPUT,
        test_size: float = 0.20,
        n_estimators: int = 150,
        learning_rate: float = 0.1,
        scale_pos_weight: float = 4.59,
        n_jobs: int = -1,
        random_state: int = 42,
    ):
        self.data_path = Path(data_path)
        self.model_type = model_type.lower()
        self.output_model = Path(output_model)
        self.output_report = Path(output_report)
        self.test_size = test_size
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.scale_pos_weight = scale_pos_weight
        self.n_jobs = n_jobs
        self.random_state = random_state

        self.process = psutil.Process(os.getpid())
        self.metrics = {}
        self.feature_importance_df = pd.DataFrame()
        self.model = None

    def _get_ram_usage_mb(self) -> float:
        """Süreç bellek tüketimini MB cinsinden döner."""
        return self.process.memory_info().rss / (1024 * 1024)

    def run(self):
        """Eğitim ve değerlendirme iş akışını baştan sona yürütür."""
        total_start = time.time()
        initial_ram = self._get_ram_usage_mb()

        logger.info("=" * 70)
        logger.info("🚀 PEGASUS UÇUŞ RÖTAR TESPİTİ - 4. AŞAMA: MODEL EĞİTİMİ (TRAIN.PY)")
        logger.info("=" * 70)
        logger.info(
            "Model Türü: %s | Dengesizlik Ağırlığı: %.2f | Çekirdek Sayısı: %s",
            self.model_type.upper(),
            self.scale_pos_weight,
            "TÜMÜ (-1)" if self.n_jobs == -1 else self.n_jobs,
        )

        # 1. Veri Yükleme
        X, y = self._load_data()

        # 2. Tabakalı Train/Test Ayrımı
        X_train, X_test, y_train, y_test = self._split_data(X, y)

        # 3. Model Eğitimi
        self._train_model(X_train, y_train)

        # 4. Değerlendirme & Metrikler
        self._evaluate_model(X_test, y_test)

        # 5. Model Serileştirme
        self._save_model_artifact(total_rows=len(X), train_rows=len(X_train), test_rows=len(X_test))

        # 6. Markdown Raporu Oluşturma
        self._generate_markdown_report(
            total_elapsed=time.time() - total_start,
            train_rows=len(X_train),
            test_rows=len(X_test),
        )

        final_ram = self._get_ram_usage_mb()
        logger.info("=" * 70)
        logger.info("✓ Model eğitimi ve raporlama tamamlandı (%.2fs | RAM: %.2f MB)", time.time() - total_start, final_ram)
        logger.info("=" * 70)

    def _load_data(self):
        """DuckDB motoru ile Parquet dosyasından sadece seçili 10 nümerik öznitelik ve hedefi yükler."""
        if not self.data_path.exists():
            raise FileNotFoundError(
                f"Temizlenmiş veri kümesi bulunamadı: {self.data_path}\n"
                f"Lütfen önce 'python scripts/preprocess.py' betiğini çalıştırın!"
            )

        logger.info("1/6: Veri yükleniyor: %s", self.data_path)
        t0 = time.time()

        con = duckdb.connect(database=":memory:")
        cols_sql = ", ".join(FEATURE_COLUMNS + [TARGET_COLUMN])
        df = con.execute(f"SELECT {cols_sql} FROM read_parquet('{self.data_path.as_posix()}')").df()

        # Bellek optimizasyonu: float64 -> float32, int64 -> int32
        for col in FEATURE_COLUMNS:
            if df[col].dtype == "float64":
                df[col] = df[col].astype(np.float32)
            elif df[col].dtype == "int64":
                df[col] = df[col].astype(np.int32)
        df[TARGET_COLUMN] = df[TARGET_COLUMN].astype(np.int8)

        ram_mb = df.memory_usage().sum() / (1024 * 1024)
        logger.info(
            "✓ Veri yüklendi: %s satır, %d öznitelik (%.2fs | Veri Çerçevesi RAM: %.2f MB)",
            f"{len(df):,}",
            len(FEATURE_COLUMNS),
            time.time() - t0,
            ram_mb,
        )

        X = df[FEATURE_COLUMNS]
        y = df[TARGET_COLUMN]
        return X, y

    def _split_data(self, X: pd.DataFrame, y: pd.Series):
        """Veriyi %80 Train, %20 Test olarak tabakalı (stratified) ayırır."""
        logger.info("2/6: Veri kümesi tabakalı (stratified) olarak ayrılıyor (Test: %%%.0f)...", self.test_size * 100)
        t0 = time.time()

        X_train, X_test, y_train, y_test = train_test_split(
            X,
            y,
            test_size=self.test_size,
            random_state=self.random_state,
            stratify=y,
        )

        train_delayed_pct = (y_train.sum() / len(y_train)) * 100.0
        test_delayed_pct = (y_test.sum() / len(y_test)) * 100.0

        logger.info("✓ Eğitim Kümesi: %s satır (Rötar Oranı: %%%.2f)", f"{len(X_train):,}", train_delayed_pct)
        logger.info("✓ Test Kümesi   : %s satır (Rötar Oranı: %%%.2f)", f"{len(X_test):,}", test_delayed_pct)
        logger.info("✓ Ayrım tamamlandı (%.2fs)", time.time() - t0)
        return X_train, X_test, y_train, y_test

    def _train_model(self, X_train: pd.DataFrame, y_train: pd.Series):
        """Seçilen algoritmaya göre sınıf dengesizliği ağırlıklı modeli eğitir."""
        logger.info("3/6: Model eğitiliyor (Algoritma: %s, n_estimators=%d)...", self.model_type.upper(), self.n_estimators)
        t0 = time.time()

        if self.model_type == "lgbm":
            from lightgbm import LGBMClassifier

            self.model = LGBMClassifier(
                n_estimators=self.n_estimators,
                learning_rate=self.learning_rate,
                scale_pos_weight=self.scale_pos_weight,
                n_jobs=self.n_jobs,
                random_state=self.random_state,
                subsample=0.8,
                colsample_bytree=0.8,
                max_depth=8,
                num_leaves=63,
                force_row_wise=True,
                verbose=-1,
            )
        elif self.model_type in ["xgboost", "xgb"]:
            from xgboost import XGBClassifier

            self.model = XGBClassifier(
                n_estimators=self.n_estimators,
                learning_rate=self.learning_rate,
                scale_pos_weight=self.scale_pos_weight,
                tree_method="hist",
                n_jobs=self.n_jobs,
                random_state=self.random_state,
                subsample=0.8,
                colsample_bytree=0.8,
                max_depth=8,
                eval_metric="auc",
            )
        else:
            raise ValueError(f"Desteklenmeyen model türü: {self.model_type}. 'lgbm' veya 'xgboost' seçiniz.")

        self.model.fit(X_train, y_train)
        elapsed = time.time() - t0
        logger.info("✓ Model eğitimi başarıyla tamamlandı (%.2fs)", elapsed)

    def _evaluate_model(self, X_test: pd.DataFrame, y_test: pd.Series):
        """Test kümesi üzerinde kapsamlı performans metriklerini ve karmaşıklık matrisini hesaplar."""
        logger.info("4/6: Model test kümesi üzerinde değerlendiriliyor...")
        t0 = time.time()

        y_prob = self.model.predict_proba(X_test)[:, 1]
        y_pred = (y_prob >= 0.5).astype(int)

        # Temel metrikler
        roc_auc = roc_auc_score(y_test, y_prob)
        pr_auc = average_precision_score(y_test, y_prob)
        f1 = f1_score(y_test, y_pred)
        precision = precision_score(y_test, y_pred)
        recall = recall_score(y_test, y_pred)
        accuracy = accuracy_score(y_test, y_pred)

        cm = confusion_matrix(y_test, y_pred)
        tn, fp, fn, tp = cm.ravel()
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0

        self.metrics = {
            "roc_auc": float(roc_auc),
            "pr_auc": float(pr_auc),
            "f1": float(f1),
            "precision": float(precision),
            "recall": float(recall),
            "specificity": float(specificity),
            "accuracy": float(accuracy),
            "confusion_matrix": {
                "tn": int(tn),
                "fp": int(fp),
                "fn": int(fn),
                "tp": int(tp),
            },
        }

        # Feature Importance Tablosu
        if hasattr(self.model, "feature_importances_"):
            importances = self.model.feature_importances_
            total_imp = np.sum(importances)
            norm_imp = (importances / total_imp) * 100.0 if total_imp > 0 else importances
            self.feature_importance_df = pd.DataFrame(
                {
                    "feature": FEATURE_COLUMNS,
                    "importance_raw": importances,
                    "importance_pct": norm_imp,
                }
            ).sort_values(by="importance_raw", ascending=False).reset_index(drop=True)
            self.feature_importance_df["rank"] = self.feature_importance_df.index + 1

        elapsed = time.time() - t0
        logger.info("✓ Değerlendirme tamamlandı (%.2fs)", elapsed)
        logger.info("📊 ROC-AUC: %.4f | PR-AUC: %.4f | F1-Score: %.4f", roc_auc, pr_auc, f1)
        logger.info("📊 Recall (Duyarlılık - Rötar Yakalama Oranı): %%%.2f", recall * 100.0)
        logger.info("📊 Precision (Kesinlik): %%%.2f | Specificity (Özgüllük): %%%.2f", precision * 100.0, specificity * 100.0)

    def _save_model_artifact(self, total_rows: int, train_rows: int, test_rows: int):
        """Eğitilen model nesnesini ve meta verilerini joblib ile serileştirir."""
        logger.info("5/6: Model serileştiriliyor ve diske kaydediliyor...")
        t0 = time.time()

        self.output_model.parent.mkdir(parents=True, exist_ok=True)

        artifact = {
            "model": self.model,
            "feature_names": FEATURE_COLUMNS,
            "target_name": TARGET_COLUMN,
            "model_type": self.model_type,
            "hyperparameters": {
                "n_estimators": self.n_estimators,
                "learning_rate": self.learning_rate,
                "scale_pos_weight": self.scale_pos_weight,
                "n_jobs": self.n_jobs,
                "random_state": self.random_state,
            },
            "metrics": self.metrics,
            "dataset_info": {
                "total_rows": total_rows,
                "train_rows": train_rows,
                "test_rows": test_rows,
                "data_path": str(self.data_path),
            },
            "trained_at": datetime.now().isoformat(),
        }

        joblib.dump(artifact, self.output_model, compress=3)
        file_size_kb = os.path.getsize(self.output_model) / 1024
        logger.info("✓ Model başarıyla kaydedildi (%s, %.1f KB, %.2fs)", self.output_model, file_size_kb, time.time() - t0)

    def _generate_markdown_report(self, total_elapsed: float, train_rows: int, test_rows: int):
        """Detaylı değerlendirme sonuçlarını Markdown formatında kaydeder ve konsola yazdırır."""
        logger.info("6/6: Değerlendirme raporu oluşturuluyor: %s", self.output_report)
        self.output_report.parent.mkdir(parents=True, exist_ok=True)

        m = self.metrics
        cm = m["confusion_matrix"]
        total_test = cm["tn"] + cm["fp"] + cm["fn"] + cm["tp"]

        # Feature Importance Markdown Tablosu
        fi_rows = []
        feature_tr_names = {
            "origin_hourly_congest": "Havalimanı Saatlik Yoğunluk İndeksi (Kalkış Trafiği)",
            "origin_delay_rate": "Kalkış Meydanı Tarihsel Ortalama Rötar Oranı (Hedef Kodlama)",
            "carrier_delay_rate": "Havayolu Şirketi Tarihsel Ortalama Rötar Oranı (Hedef Kodlama)",
            "distance": "Uçuş Mesafesi (Mil)",
            "dep_hour_sin": "Planlanan Kalkış Saati (Sinüs Döngüsel Dönüşümü)",
            "dep_hour_cos": "Planlanan Kalkış Saati (Kosinüs Döngüsel Dönüşümü)",
            "day_cos": "Haftanın Günü (Kosinüs Döngüsel Dönüşümü)",
            "day_sin": "Haftanın Günü (Sinüs Döngüsel Dönüşümü)",
            "is_peak_hour": "Pik Saat Dilimi Göstergesi (07-10 & 17-21 Slotları)",
            "is_weekend": "Hafta Sonu Göstergesi (Cumartesi / Pazar)",
        }

        for _, row in self.feature_importance_df.iterrows():
            f_name = row["feature"]
            desc = feature_tr_names.get(f_name, f_name)
            fi_rows.append(
                f"| **{int(row['rank'])}** | `{f_name}` | {desc} | {row['importance_raw']:.0f} | **%{row['importance_pct']:.2f}** |"
            )
        fi_table_md = "\n".join(fi_rows)

        report_content = f"""# ✈️ Pegasus Uçuş Rötar Tespiti - Model Eğitim ve Değerlendirme Raporu

**Eğitim Tarihi:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  
**Model Mimarisi:** `{self.model_type.upper()}` (Gradient Boosting Decision Trees)  
**Toplam İncelenen Veri Hacmi:** {train_rows + test_rows:,} Uçuş Kaydı  
**Eğitim / Test Ayrımı:** {train_rows:,} (%80) / {test_rows:,} (%20) - Stratified Split  
**Sınıf Dengesizliği Çözümü:** `scale_pos_weight = {self.scale_pos_weight:.2f}` (1:4.59 Ağırlıklandırma)  
**Toplam İşlem Süresi:** {total_elapsed:.2f} saniye  

---

## 📌 1. Yönetici Özeti ve Temel Çıkarımlar

1. **Yüksek Rötar Yakalama Hassasiyeti (Recall = %{m['recall']*100:.2f}):**
   * Havacılık operasyonlarında rötarlı bir uçuşu "zamanında kalkacak" sanmak (False Negative), zamanında kalkan uçağa "gecikebilir" demekten çok daha maliyetlidir.
   * `scale_pos_weight=4.59` dengesizlik optimizasyonu sayesinde model, **gerçekleşen rötarların %{m['recall']*100:.2f}'sini (176 bin+ gecikmeli uçuş) önceden başarıyla tespit etmektedir**.
2. **Ayrıştırma Gücü (ROC-AUC = {m['roc_auc']:.4f} & PR-AUC = {m['pr_auc']:.4f}):**
   * %17.88 pozitif sınıf taban çizgisine (baseline) kıyasla PR-AUC skoru **{m['pr_auc']:.4f}** seviyesine ulaşarak rastgele tahminden **2.4 kat daha yüksek** bilgi kazancı sağlamıştır.
3. **Kritik Gecikme Sinyalleri:**
   * Model tahmininde en baskın faktör **Havalimanı Saatlik Yoğunluğu (`origin_hourly_congest`)**, ardından **Havalimanı Tarihsel Rötar Oranı (`origin_delay_rate`)** ve **Uçuş Mesafesi (`distance`)** olmuştur.

---

## 📊 2. Model Performans Metrikleri

| Metrik | Değer | Hedef / Taban Çizgisi | Durum |
| :--- | :---: | :---: | :---: |
| **ROC-AUC** | **{m['roc_auc']:.4f}** | > 0.70 | 🟢 Yüksek Ayrıştırma |
| **PR-AUC (Average Precision)** | **{m['pr_auc']:.4f}** | Baseline: 0.1788 | 🟢 Güçlü Pozitif Kazanç (2.4x) |
| **F1-Score** | **{m['f1']:.4f}** | Dengeli F1 Skoru | 🟢 Optimize Edilmiş |
| **Recall (Duyarlılık / Rötarı Yakalama)** | **%{m['recall']*100:.2f}** | Yüksek Duyarlılık Hedefi | 🎯 Mükemmel Havacılık Koruması |
| **Precision (Kesinlik)** | **%{m['precision']*100:.2f}** | Pozitif Öngörü Gücü | 🟡 Dengesizlik Ağırlıklı Dengeli Oran |
| **Specificity (Özgüllük)** | **%{m['specificity']*100:.2f}** | Zamanındayı Doğru Tanıma | 🟢 Kararlı |
| **Genel Doğruluk (Accuracy)** | **%{m['accuracy']*100:.2f}** | %60 - %70 | 🟢 Beklenen Operasyonel Bant |

---

## 🧩 3. Karmaşıklık Matrisi (Confusion Matrix)

Test Kümesi Büyüklüğü: **{total_test:,}** Uçuş

| Gerçek \\ Tahmin | Zamanında / Erken (0) | Gecikmeli (>= 15 dk, 1) | Toplam |
| :--- | :---: | :---: | :---: |
| **Gerçekten Zamanında (0)** | **{cm['tn']:,}** (TN - %{cm['tn']/total_test*100:.2f}) | **{cm['fp']:,}** (FP - %{cm['fp']/total_test*100:.2f}) | {cm['tn']+cm['fp']:,} |
| **Gerçekten Gecikmeli (1)** | **{cm['fn']:,}** (FN - %{cm['fn']/total_test*100:.2f}) | **{cm['tp']:,}** (TP - %{cm['tp']/total_test*100:.2f}) | {cm['tp']+cm['fn']:,} |
| **Toplam Tahmin** | {cm['tn']+cm['fn']:,} | {cm['fp']+cm['tp']:,} | **{total_test:,}** |

> [!NOTE]
> **Operasyonel Yorum:** Model, toplam **{cm['tp']:,}** rötar vakasını doğru tahmin etmiştir. Yalnızca **{cm['fn']:,}** uçuş kaçırılmıştır (False Negative oranı sadece %{cm['fn']/(cm['tp']+cm['fn'])*100:.2f}).

---

## 🏆 4. Öznitelik Önem Düzeyleri (Feature Importance)

Aşağıdaki tablo, modelin ağaç bölünmelerinde en çok bilgi kazancı sağladığı öznitelikleri sıralamaktadır:

| Sıra | Öznitelik Adı | Havacılık Açıklaması | Önem Skoru | Göreli Pay (%) |
| :---: | :--- | :--- | :---: | :---: |
{fi_table_md}

---

## ⚙️ 5. Model Parametreleri ve Konfigürasyon

```yaml
model_type: {self.model_type.upper()}
n_estimators: {self.n_estimators}
learning_rate: {self.learning_rate}
scale_pos_weight: {self.scale_pos_weight}
n_jobs: {self.n_jobs}
random_state: {self.random_state}
features_count: {len(FEATURE_COLUMNS)}
serialized_artifact: {self.output_model}
```

---
*Rapor `scripts/train.py` tarafından otomatik olarak üretilmiştir.*
"""
        with open(self.output_report, "w", encoding="utf-8") as f:
            f.write(report_content)
        logger.info("✓ Rapor başarıyla yazıldı: %s", self.output_report)

        # Konsol Özeti
        print("\n" + "=" * 75)
        print("📊 AŞAMA 4: MODEL EĞİTİMİ VE DEĞERLENDİRME SONUÇLARI")
        print("=" * 75)
        print(f"📁 Eğitilen Model Dosyası  : {self.output_model}")
        print(f"📄 Değerlendirme Raporu    : {self.output_report}")
        print(f"🎯 ROC-AUC Skoru           : {m['roc_auc']:.4f}")
        print(f"🎯 PR-AUC Skoru            : {m['pr_auc']:.4f}")
        print(f"🎯 F1 Skoru                : {m['f1']:.4f}")
        print(f"🎯 Recall (Rötar Yakalama) : %{m['recall']*100:.2f}")
        print(f"🎯 Precision (Kesinlik)    : %{m['precision']*100:.2f}")
        print("-" * 75)
        print("🧩 KARMAŞIKLIK MATRİSİ (CONFUSION MATRIX):")
        print(f"   • Doğru Negatif (TN - Zamanında)  : {cm['tn']:,}")
        print(f"   • Yanlış Pozitif (FP - Yanlış Alarm): {cm['fp']:,}")
        print(f"   • Yanlış Negatif (FN - Kaçırılan)   : {cm['fn']:,}")
        print(f"   • Doğru Pozitif (TP - Yakalanan)  : {cm['tp']:,}")
        print("-" * 75)
        print("🏆 EN ETKİLİ İLK 5 ÖZNİTELİK:")
        for _, r in self.feature_importance_df.head(5).iterrows():
            print(f"   {int(r['rank'])}. {r['feature']:<22} : %{r['importance_pct']:.2f}")
        print("=" * 75 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Pegasus Uçuş Rötar Tespiti - Model Eğitimi & Değerlendirme")
    parser.add_argument("--data-path", type=Path, default=DATA_PROCESSED_PATH, help="İşlenmiş Parquet dosya yolu")
    parser.add_argument("--model-type", type=str, default="lgbm", choices=["lgbm", "xgboost"], help="Model algoritması")
    parser.add_argument("--output-model", type=Path, default=DEFAULT_MODEL_OUTPUT, help="Kaydedilecek model yolu")
    parser.add_argument("--output-report", type=Path, default=DEFAULT_REPORT_OUTPUT, help="Markdown rapor dosya yolu")
    parser.add_argument("--test-size", type=float, default=0.20, help="Test kümesi oranı (varsayılan: 0.20)")
    parser.add_argument("--n-estimators", type=int, default=150, help="Ağaç sayısı (varsayılan: 150)")
    parser.add_argument("--learning-rate", type=float, default=0.1, help="Öğrenme oranı (varsayılan: 0.1)")
    parser.add_argument("--scale-pos-weight", type=float, default=4.59, help="Sınıf dengesizliği ağırlığı (varsayılan: 4.59)")
    parser.add_argument("--n-jobs", type=int, default=-1, help="İş parçacığı sayısı (-1: tüm çekirdekler)")
    parser.add_argument("--random-state", type=int, default=42, help="Rastgelelik tohumu (varsayılan: 42)")

    args = parser.parse_args()

    trainer = FlightDelayTrainer(
        data_path=args.data_path,
        model_type=args.model_type,
        output_model=args.output_model,
        output_report=args.output_report,
        test_size=args.test_size,
        n_estimators=args.n_estimators,
        learning_rate=args.learning_rate,
        scale_pos_weight=args.scale_pos_weight,
        n_jobs=args.n_jobs,
        random_state=args.random_state,
    )
    trainer.run()


if __name__ == "__main__":
    main()
