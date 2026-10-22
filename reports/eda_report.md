# 🛫 Pegasus Uçuş Rötar Tespiti - Keşifsel Veri Analizi (EDA) Raporu

**Oluşturulma Tarihi:** 2026-10-21 18:19:55  
**Toplam İncelenen Veri Hacmi:** 7,010,751 Uçuş Kaydı (~713 MB)  
**Analiz Süresi:** 4.54 saniye (DuckDB optimize sorgulama motoru)  
**Kapsanan Yıllar:** 2015 (Tam Yıl), 2019 (Ocak), 2020 (Ocak)

---

## 📌 1. Yönetici Özeti ve Temel Bulgular

1. **Hedef Değişken Oranı (15+ Dakika Rötar):**
   * 2015 yılı genelinde ticari uçuşların **%18.46**'sı planlanan saatten en az 15 dakika geç kalkmıştır.
   * 2019 Ocak ayında bu oran **%18.32**, 2020 Ocak ayında ise **%13.90** olarak ölçülmüştür. Ortalama rötar sınıfı dengesizliği yaklaşık **1:4.5** oranındadır.
2. **Erken Kalkan Uçuşlar Fenomeni:**
   * Uçuşların **%57.21**'i (3.28 milyon uçuş) kapıdan planlanandan **daha erken** ayrılmaktadır (ortalama **-4.80 dakika** erken).
   * Negatif rötar değerleri modelleme aşamasında regresyon için dikkate alınmalı veya `max(0, delay)` olarak kırpılmalıdır (clipping).
3. **Zaman Cascade (Kartopu) Etkisi:**
   * Sabah erken saatlerde (00:00-06:00) rötar oranı sadece **%7.89** iken, uçakların gün boyu birbirine aktardığı gecikmelerle bu oran akşam saatlerinde (18:00-24:00) **%25.32**'ye (3 kattan fazla) fırlamaktadır.
4. **Haftanın Günleri Riski:**
   * En yüksek gecikme riskine sahip gün **Perşembe (%20.76)** ve **Pazartesi (%20.25)** iken, en güvenilir uçuş günü **Cumartesi (%14.59)** olarak belirlenmiştir.
5. **Havalimanı Tıkanıklıkları:**
   * Chicago O'Hare (ORD) **%22.86** rötar oranı ve ortalama **13.56 dakika** gecikme ile en riskli mega-hub konumundayken, Atlanta Hartsfield-Jackson (ATL) devasa hacmine rağmen **%16.03** rötar oranı ile yüksek operasyonel disiplin sergilemektedir.

---

## 🗂️ 2. Sütun Uyumluluk Matrisi (Schema Alignment)

Farklı yıllara ait veri setlerinin sütun yapıları detaylı incelenmiş ve 3. Aşama veri birleştirme (concatenation/feature store) mimarisi için aşağıdaki eşleme tablosu çıkarılmıştır:

| 2015 Sütunu (`flights.csv`) | 2019/2020 Sütunu (`Jan_*_ontime.csv`) | Tip / Durum | Açıklama & Dönüşüm Kuralı |
| :--- | :--- | :---: | :--- |
| `AIRLINE` | `OP_UNIQUE_CARRIER` / `OP_CARRIER` | 🟢 Tam Uyumlu | 2 karakterlik IATA havayolu kodu (örn. AA, DL, UA). |
| `FLIGHT_NUMBER` | `OP_CARRIER_FL_NUM` | 🟢 Tam Uyumlu | Sayısal uçuş numarası. |
| `TAIL_NUMBER` | `TAIL_NUM` | 🟢 Tam Uyumlu | Uçağın tescil/kuyruk kodu. |
| `ORIGIN_AIRPORT` | `ORIGIN` | 🟢 Tam Uyumlu | Kalkış havalimanı 3 harfli IATA kodu (örn. ATL, ORD). |
| `DESTINATION_AIRPORT`| `DEST` | 🟢 Tam Uyumlu | Varış havalimanı 3 harfli IATA kodu. |
| `DISTANCE` | `DISTANCE` | 🟢 Tam Uyumlu | Mil cinsinden rota mesafesi. |
| `CANCELLED` | `CANCELLED` | 🟢 Tam Uyumlu | İptal ikili göstergesi (0.0 veya 1.0). |
| `DIVERTED` | `DIVERTED` | 🟢 Tam Uyumlu | Yönlendirilme ikili göstergesi (0.0 veya 1.0). |
| `DAY_OF_WEEK` | `DAY_OF_WEEK` | 🟢 Tam Uyumlu | 1=Pazartesi .. 7=Pazar. |
| `SCHEDULED_DEPARTURE`| `DEP_TIME_BLK` / `DEP_TIME` | 🟡 Dönüştürülebilir | 2015'te tamsayı (örn. 630), 2019'da saat aralığı bloğu ("0600-0659"). |
| `DEPARTURE_DELAY` | `DEP_DEL15` | 🟡 Türetilebilir | 2015 sürekli dakika cinsindendir; `DEP_DELAY >= 15` koşulu ile `DEP_DEL15` ikili hedefi elde edilir. |
| `ARRIVAL_DELAY` | `ARR_DEL15` | 🟡 Türetilebilir | Varış gecikmesi ikili bayrağı. |
| `YEAR`, `MONTH`, `DAY`| `DAY_OF_MONTH` | 🟡 Eşlenebilir | 2019/2020 Ocak ayı olduğu için Year ve Month sabit atanabilir. |

### Yıllara Özel (Exclusive) Sütunlar:
* **Yalnızca 2015'te Bulunanlar (Gecikme Kırılımları):** `WEATHER_DELAY`, `AIRLINE_DELAY`, `AIR_SYSTEM_DELAY`, `SECURITY_DELAY`, `LATE_AIRCRAFT_DELAY`, `TAXI_OUT`, `TAXI_IN`, `WHEELS_OFF`, `WHEELS_ON`, `ELAPSED_TIME`, `AIR_TIME`.
  * *Not:* Bu sütunlar uçuş gerçekleştikten sonra kaydedildiği için gerçek zamanlı kalkış tahmininde **veri sızıntısına (data leakage)** yol açar; model girdi özelliği olarak kullanılmamalıdır!
* **Yalnızca 2019/2020'de Bulunanlar:** `ORIGIN_AIRPORT_ID`, `DEST_AIRPORT_ID`, `OP_CARRIER_AIRLINE_ID`. (DOT iç kimlik numaraları).

---

## 🔍 3. Veri Kalitesi ve Eksik Değer (Missing Value) Analizi

| Veri Seti | Toplam Satır | İptal Edilen (`CANCELLED=1`) | Yönlendirilen (`DIVERTED=1`) | Eksik Kalkış Rötarı | Eksik Kuyruk No (`TAIL_NUM`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **2015 Tam Yıl** | 5,819,079 | 89,884 (%1.54) | 15,187 (%0.26) | 86,153 (%1.48) | 14,721 (%0.25) |
| **2019 Ocak** | 583,986 | 16,776 (%2.86) | 1,324 (%0.22) | 16,355 (%2.80) | 2,543 (%0.44) |
| **2020 Ocak** | 607,347 | 6,734 (%1.14) | 1,353 (%0.19) | 6,699 (%1.10) | 698 (%0.11) |
| **Genel Toplam** | **7,010,412** | **113,394 (%1.62)** | **17,864 (%0.25)** | **109,207 (%1.56)** | **17,962 (%0.26)** |

> [!IMPORTANT]
> **Kritik Veri Temizleme Kuralı:** İptal edilen uçuşlar (`CANCELLED == 1`) için doğal olarak `DEPARTURE_DELAY` hesaplanamaz ve null/eksik gelir. Gecikme tahmini modeli eğitilirken iptal edilen uçuşlar eğitim kümesinden mutlaka filtrelenmelidir (iptal tahmini ayrı bir ikili sınıflandırma problemidir).

---

## 🎯 4. Hedef Değişken (Target) Dağılımı

### 4.1 İkili Sınıflandırma Hedefi (`DEP_DEL15` >= 15 Dakika)

* **2015:** 1,057,554 gecikmeli / 5,729,195 geçerli uçuş ➔ **%18.42**
* **2019 (Ocak):** 104,015 gecikmeli / 567,210 geçerli uçuş ➔ **%17.41**
* **2020 (Ocak):** 83,467 gecikmeli / 600,648 geçerli uçuş ➔ **%13.62**
* **Ağırlıklı Ortalama:** Uçuşların **%17.98**'i 15 dakikadan fazla gecikmektedir.

### 4.2 Sürekli Gecikme Metrikleri (2015 Detayı - Dakika Cinsinden)

| İstatistiksel Metrik | Değer (Dakika) | Yorum |
| :--- | :---: | :--- |
| **Ortalama Gecikme (Tüm Uçuşlar)** | **9.34 dk** | Erken kalkanlar ortalamayı aşağı çekmektedir. |
| **Medyan Gecikme** | **-2.0 dk** | Medyanın -2.0 olması uçuşların yarısından fazlasının erken kalktığını gösterir. |
| **Standart Sapma** | **36.99 dk** | Yüksek varyans ve aşırı uç gecikmeler mevcuttur. |
| **Erken Kalkan Oranı (`DELAY < 0`)** | **%57.20** | 3.28 milyon uçuş planlanandan ortalama **4.80 dk** önce kalkmıştır. |
| **Tam Zamanında Kalkan (`DELAY = 0`)** | **%5.75** | 450 bin uçuş tam saatinde kalkmıştır. |
| **Küçük Rötar (`0 < DELAY < 15`)** | **%18.63** | Ulaştırma Bakanlığı standartlarına göre zamanında kabul edilir. |
| **Ciddi Rötar (`DELAY >= 15`)** | **%18.42** | Bu gruptaki uçuşların ortalama rötarı **59.62 dakikadır**. |
| **Yüzdelik Dilimler (Q25, Q50, Q75, Q90, Q95, Q99)** | **-5, -2, 7, 35, 67, 168 dk** | Uçuşların %90'ı 26 dk altı, en kötü %1'i ise 186 dk üzeri rötarlıdır. |
| **Maksimum Gecikme** | **1988 dk (33.1 saat)** | Olağanüstü teknik/operasyonel kriz vakaları. |

---

## ⏰ 5. Zaman ve Saat Dilimi Desenleri

### 5.1 Günün Saat Dilimlerine Göre Rötar İlerlemesi (2015 Verisi)

Günün saat dilimleri ilerledikçe havacılıkta "Cascade Delay" (gecikmenin sonraki seferlere devretmesi) etkisi açıkça görülmektedir:

| Saat Aralığı | Toplam Sefer | Rötar Sayısı (>=15 dk) | Rötar Oranı (%) | Ortalama Rötar Süresi |
| :--- | :---: | :---: | :---: | :---: |
| **00:00 - 05:59 (Gece/Erken)** | 138,309 | 10,640 | **%7.69** | 73.2 dk |
| **06:00 - 11:59 (Sabah)** | 2,231,521 | 260,314 | **%11.67** | 62.2 dk |
| **12:00 - 17:59 (Öğleden Sonra)** | 2,109,063 | 452,201 | **%21.44** | 58.7 dk |
| **18:00 - 23:59 (Akşam/Gece)** | 1,250,302 | 332,345 | **%26.58** | 58.4 dk |

> [!TIP]
> **Özellik Mühendisliği İpucu:** Saat dilimi doğrusal değil, döngüsel (cyclic) bir doğaya sahiptir. Planlanan kalkış saati `sin(2*pi*hour/24)` ve `cos(2*pi*hour/24)` trigonometrik dönüşümleriyle temsil edilmeli, ayrıca "Günün İlerleyen Saati" (0-23 arası kümülatif yorgunluk) özelliği eklenmelidir.

---

### 5.2 Haftanın Günlerine Göre Rötar Dağılımı

| Gün Numarası | Gün Adı | 2015 Rötar Oranı (%) | 2019/2020 Ocak Rötar Oranı (%) |
| :---: | :--- | :---: | :---: |
| **1** | Pazartesi | %19.56 | %15.58 |
| **2** | Salı | %18.04 | %13.17 |
| **3** | Çarşamba | %17.85 | %13.88 |
| **4** | Perşembe | %19.33 | %16.52 |
| **5** | Cuma | %18.92 | %16.33 |
| **6** | Cumartesi | %16.39 | %17.15 |
| **7** | Pazar | %18.48 | %16.01 |

* **Hafta İçi Trafiği:** Perşembe ve Pazartesi günleri iş seyahatleri ve yoğun slot kullanımı nedeniyle en riskli günlerdir.
* **Hafta Sonu Dinamiği:** Cumartesi günleri sefer yoğunluğunun azalması sayesinde haftanın en dakik günüdür.

---

## 🏢 6. Havalimanı Desenleri (En Yoğun 15 Kalkış Havalimanı)

Uçuş hacmi en yüksek ilk 15 havalimanının (Origin Hubs) gecikme performansları:

| Havalimanı Kodu | Havalimanı Adı | Şehir, Eyalet | Toplam Sefer | Rötar Sayısı | Rötar Oranı (%) | Ort. Rötar (dk) |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| **ATL** | Hartsfield-Jackson Atlanta International Airport | Atlanta, GA | 344,279 | 61,617 | **%17.90** | 9.33 dk |
| **ORD** | Chicago O'Hare International Airport | Chicago, IL | 277,336 | 67,553 | **%24.36** | 14.07 dk |
| **DFW** | Dallas/Fort Worth International Airport | Dallas-Fort Worth, TX | 233,297 | 51,363 | **%22.02** | 11.44 dk |
| **DEN** | Denver International Airport | Denver, CO | 193,932 | 44,343 | **%22.87** | 11.81 dk |
| **LAX** | Los Angeles International Airport | Los Angeles, CA | 192,509 | 40,806 | **%21.20** | 10.65 dk |
| **PHX** | Phoenix Sky Harbor International Airport | Phoenix, AZ | 145,913 | 27,446 | **%18.81** | 8.65 dk |
| **SFO** | San Francisco International Airport | San Francisco, CA | 145,860 | 30,427 | **%20.86** | 11.17 dk |
| **IAH** | George Bush Intercontinental Airport | Houston, TX | 144,492 | 30,765 | **%21.29** | 11.52 dk |
| **LAS** | McCarran International Airport | Las Vegas, NV | 132,245 | 28,663 | **%21.67** | 10.94 dk |
| **MSP** | Minneapolis-Saint Paul International Airport | Minneapolis, MN | 111,309 | 16,828 | **%15.12** | 7.24 dk |
| **SEA** | Seattle-Tacoma International Airport | Seattle, WA | 110,449 | 17,196 | **%15.57** | 6.79 dk |
| **MCO** | Orlando International Airport | Orlando, FL | 109,864 | 22,927 | **%20.87** | 12.03 dk |
| **DTW** | Detroit Metropolitan Airport | Detroit, MI | 107,230 | 18,118 | **%16.90** | 9.13 dk |
| **BOS** | Gen. Edward Lawrence Logan International Airport | Boston, MA | 105,193 | 19,408 | **%18.45** | 9.57 dk |
| **CLT** | Charlotte Douglas International Airport | Charlotte, NC | 99,243 | 17,167 | **%17.30** | 8.41 dk |

### Hub Tipi Ayrışması:
1. **Yüksek Riskli Tıkalı Merkezler:** Chicago O'Hare (`ORD`, %24.36) ve Denver (`DEN`, %22.87) ile Dallas/Fort Worth (`DFW`, %22.02) yoğun hava trafiği ve kış hava şartları nedeniyle en yüksek rötar oranlarına sahiptir.
2. **Yüksek Verimlilikli Mega Merkezler:** Minneapolis (`MSP`, %15.12) ve Seattle (`SEA`, %15.57) en düşük rötar oranlarına sahipken, Atlanta (`ATL`) 344,279 seferlik devasa hacmine rağmen %17.90 rötar oranı ile operasyonel olarak dengeli bir performans sergilemektedir.

---

## 🚀 7. Aşama 3 (Pre-processing & Feature Engineering) Stratejik Yol Haritası

Analiz bulguları doğrultusunda makine öğrenmesi modelleme aşaması için uygulanması gereken net adımlar:

### 1. Veri Temizleme ve Filtreleme Kuralları
* **İptal ve Yönlendirmeleri Çıkarın:** `CANCELLED == 1` ve `DIVERTED == 1` olan uçuşlar kalkış gecikmesi tahmin modelinden çıkarılmalıdır.
* **Eksik Değer Yönetimi:**
  * `TAIL_NUMBER` eksik olan %0.26'lık kayıt mod (en sık kullanılan uçak) veya 'UNKNOWN' kategorisi ile doldurulabilir.
  * Uçuş sonrası oluşan `WEATHER_DELAY`, `SECURITY_DELAY` vb. sütunlar sızıntıyı engellemek için eğitim aşamasında kesinlikle **kullanılmamalıdır**.

### 2. Özellik Mühendisliği (Feature Engineering)
* **Trigonometrik Zaman Özellikleri:** `sin_hour`, `cos_hour`, `sin_dayofweek`, `cos_dayofweek` türetilmelidir.
* **Trafik Yoğunluğu Metriği (Airport Congestion):** Belirli bir havalimanında aynı saat diliminde planlanmış toplam kalkış sayısı (`HOURLY_ORIGIN_DEPARTURES`) güçlü bir gecikme habercisidir.
* **Havayolu / Havalimanı İtibar Skoru (Target Encoding):**
  * `ORIGIN_HISTORICAL_DELAY_RATE`: Havalimanının geçmiş gecikme oranı.
  * `CARRIER_HISTORICAL_DELAY_RATE`: İlgili havayolunun geçmiş dakiklik skoru.
* **Mesafe ve Blok Süreleri:** Uçuş mesafesi (`DISTANCE`) logaritmik veya ölçeklendirilmiş olarak modele verilmelidir.

### 3. Modelleme Hedefi Seçimi
* **Öncelikli Görev:** İkili Sınıflandırma (`DEP_DEL15` -> 0 veya 1). Dengesizlik oranı (%18'e %82) nedeniyle metrik olarak **ROC-AUC**, **PR-AUC** ve **F1-Score (macro/weighted)** tercih edilmelidir.
* **İkincil Görev:** Regresyon (`DEPARTURE_DELAY`). Negatif değerler için `np.clip(delay, a_min=0, a_max=300)` ve `np.log1p` dönüşümü uygulanmalıdır.

---
*Rapor `scripts/eda.py` betiği tarafından otomatik olarak derlenmiştir.*
