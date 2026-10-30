# ✈️ Pegasus OCC - Çoklu Regresyon (Ensemble), Kuantil Regresyon ve XAI Raporu

**Eğitim Tarihi:** 2026-10-30 11:42:06  
**Toplam Operasyonel Kohort Kaydı:** 26,220 (Train: 20,976 / Test: 5,244)  
**Üretim Paketi:** `saved_models/delay_ensemble_bundle.joblib`  
**Toplam Eğitim Süresi:** 7.83 saniye  

---

## 📊 1. Çoklu Regresyon Modelleri Test Kümesi Karşılaştırması

| Model Mimarisi | MAE (Ort. Mutlak Hata) | RMSE (Kök Ort. Kare Hata) | $R^2$ (Açıklayıcılık) |
| :--- | :---: | :---: | :---: |
| Random Forest Regressor (`Bagging`) | **3.67 dk** | **4.86 dk** | **0.6673** |
| LightGBM Quantile Medyan (`alpha=0.50`) | **3.75 dk** | **5.02 dk** | **0.6438** |
| **Hibrit Ensemble + Medyan (`Üretim Modeli`)** | **3.81 dk** | **5.08 dk** | **0.6359** |
| Ağırlıklı Çoklu Regresyon (`Ensemble`) | **3.91 dk** | **5.19 dk** | **0.6206** |
| LightGBM Regressor (`RMSE / L2`) | **4.18 dk** | **5.51 dk** | **0.5722** |
| XGBoost Regressor (`tree_method=hist`) | **4.20 dk** | **5.52 dk** | **0.5699** |
| LightGBM Regressor (`Huber Loss`) | **4.23 dk** | **5.76 dk** | **0.5322** |

---

## 🎯 2. Dar Aralık Kuantil Regresyon (`alpha=0.15`, `0.50`, `0.85`) Performansı

* **Alt Sınır (`alpha=0.15`) Pinball Loss:** `1.025` (Ort. Alt Sınır: `11.6 dk`)
* **Medyan (`alpha=0.50`) Pinball Loss:** `1.874` (Ort. Medyan: `15.8 dk`)
* **Üst Sınır (`alpha=0.85`) Pinball Loss:** `1.210` (Ort. Üst Sınır: `20.7 dk`)
* **Ortalama Güven Aralığı Genişliği:** **9.06 dakika** (Medyan Genişlik: **8.86 dakika**)
* **Test Kümesi Ampirik Kapsama Oranı (%70 Hedef Bandı):** **%65.7**

---

## ⚖️ 3. Ensemble Model Ağırlıkları

```json
{'lgbm_huber': 0.218, 'lgbm_rmse': 0.2384, 'xgb_hist': 0.2371, 'random_forest': 0.3065}
```
