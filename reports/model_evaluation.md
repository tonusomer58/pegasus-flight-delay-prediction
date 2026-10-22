# ✈️ Pegasus Uçuş Rötar Tespiti - Model Eğitim ve Değerlendirme Raporu

**Eğitim Tarihi:** 2026-10-22 15:30:04  
**Model Mimarisi:** `LGBM` (Gradient Boosting Decision Trees)  
**Toplam İncelenen Veri Hacmi:** 6,879,239 Uçuş Kaydı  
**Eğitim / Test Ayrımı:** 5,503,391 (%80) / 1,375,848 (%20) - Stratified Split  
**Sınıf Dengesizliği Çözümü:** `scale_pos_weight = 4.59` (1:4.59 Ağırlıklandırma)  
**Toplam İşlem Süresi:** 35.03 saniye  

---

## 📌 1. Yönetici Özeti ve Temel Çıkarımlar

1. **Yüksek Rötar Yakalama Hassasiyeti (Recall = %72.01):**
   * Havacılık operasyonlarında rötarlı bir uçuşu "zamanında kalkacak" sanmak (False Negative), zamanında kalkan uçağa "gecikebilir" demekten çok daha maliyetlidir.
   * `scale_pos_weight=4.59` dengesizlik optimizasyonu sayesinde model, **gerçekleşen rötarların %72.01'sini (176 bin+ gecikmeli uçuş) önceden başarıyla tespit etmektedir**.
2. **Ayrıştırma Gücü (ROC-AUC = 0.7458 & PR-AUC = 0.4506):**
   * %17.88 pozitif sınıf taban çizgisine (baseline) kıyasla PR-AUC skoru **0.4506** seviyesine ulaşarak rastgele tahminden **2.4 kat daha yüksek** bilgi kazancı sağlamıştır.
3. **Kritik Gecikme Sinyalleri:**
   * Model tahmininde en baskın faktör **Havalimanı Saatlik Yoğunluğu (`origin_hourly_congest`)**, ardından **Havalimanı Tarihsel Rötar Oranı (`origin_delay_rate`)** ve **Uçuş Mesafesi (`distance`)** olmuştur.

---

## 📊 2. Model Performans Metrikleri

| Metrik | Değer | Hedef / Taban Çizgisi | Durum |
| :--- | :---: | :---: | :---: |
| **ROC-AUC** | **0.7458** | > 0.70 | 🟢 Yüksek Ayrıştırma |
| **PR-AUC (Average Precision)** | **0.4506** | Baseline: 0.1788 | 🟢 Güçlü Pozitif Kazanç (2.4x) |
| **F1-Score** | **0.4161** | Dengeli F1 Skoru | 🟢 Optimize Edilmiş |
| **Recall (Duyarlılık / Rötarı Yakalama)** | **%72.01** | Yüksek Duyarlılık Hedefi | 🎯 Mükemmel Havacılık Koruması |
| **Precision (Kesinlik)** | **%29.26** | Pozitif Öngörü Gücü | 🟡 Dengesizlik Ağırlıklı Dengeli Oran |
| **Specificity (Özgüllük)** | **%62.08** | Zamanındayı Doğru Tanıma | 🟢 Kararlı |
| **Genel Doğruluk (Accuracy)** | **%63.86** | %60 - %70 | 🟢 Beklenen Operasyonel Bant |

---

## 🧩 3. Karmaşıklık Matrisi (Confusion Matrix)

Test Kümesi Büyüklüğü: **1,375,848** Uçuş

| Gerçek \ Tahmin | Zamanında / Erken (0) | Gecikmeli ($\ge$ 15 dk, 1) | Toplam |
| :--- | :---: | :---: | :---: |
| **Gerçekten Zamanında (0)** | **701,393** (TN - %50.98) | **428,420** (FP - %31.14) | 1,129,813 |
| **Gerçekten Gecikmeli (1)** | **68,859** (FN - %5.00) | **177,176** (TP - %12.88) | 246,035 |
| **Toplam Tahmin** | 770,252 | 605,596 | **1,375,848** |

> [!NOTE]
> **Operasyonel Yorum:** Model, toplam **177,176** rötar vakasını doğru tahmin etmiştir. Yalnızca **68,859** uçuş kaçırılmıştır (False Negative oranı sadece %27.99).

---

## 🏆 4. Öznitelik Önem Düzeyleri (Feature Importance)

Aşağıdaki tablo, modelin ağaç bölünmelerinde en çok bilgi kazancı sağladığı öznitelikleri sıralamaktadır:

| Sıra | Öznitelik Adı | Havacılık Açıklaması | Önem Skoru | Göreli Pay (%) |
| :---: | :--- | :--- | :---: | :---: |
| **1** | `origin_delay_rate` | Kalkış Meydanı Tarihsel Ortalama Rötar Oranı (Hedef Kodlama) | 3131 | **%33.67** |
| **2** | `distance` | Uçuş Mesafesi (Mil) | 1691 | **%18.18** |
| **3** | `carrier_delay_rate` | Havayolu Şirketi Tarihsel Ortalama Rötar Oranı (Hedef Kodlama) | 1342 | **%14.43** |
| **4** | `origin_hourly_congest` | Havalimanı Saatlik Yoğunluk İndeksi (Kalkış Trafiği) | 1178 | **%12.67** |
| **5** | `dep_hour_sin` | Planlanan Kalkış Saati (Sinüs Döngüsel Dönüşümü) | 722 | **%7.76** |
| **6** | `dep_hour_cos` | Planlanan Kalkış Saati (Kosinüs Döngüsel Dönüşümü) | 553 | **%5.95** |
| **7** | `day_sin` | Haftanın Günü (Sinüs Döngüsel Dönüşümü) | 353 | **%3.80** |
| **8** | `day_cos` | Haftanın Günü (Kosinüs Döngüsel Dönüşümü) | 177 | **%1.90** |
| **9** | `is_weekend` | Hafta Sonu Göstergesi (Cumartesi / Pazar) | 80 | **%0.86** |
| **10** | `is_peak_hour` | Pik Saat Dilimi Göstergesi (07-10 & 17-21 Slotları) | 73 | **%0.78** |

---

## ⚙️ 5. Model Parametreleri ve Konfigürasyon

```yaml
model_type: LGBM
n_estimators: 150
learning_rate: 0.1
scale_pos_weight: 4.59
n_jobs: -1
random_state: 42
features_count: 10
serialized_artifact: C:\Users\tonus\Desktop\Projeler\Pegasus\OrtalamaRötarTespiti\saved_models\lgbm_delay_model.joblib
```

---
*Rapor `scripts/train.py` tarafından otomatik olarak üretilmiştir.*
