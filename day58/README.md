<p align="center">
  <img src="assets/hero_proje.svg" width="100%" alt="Gün 58 — Kalkınma atlası: PCA + kümeleme ve 27 algoritmalık yarış">
</p>

<div align="center">

# 🌐 Gün 58 — Önce Sıkıştır, Sonra Grupla: PCA + Kümeleme ile Kalkınma Atlası

![scikit-learn](https://img.shields.io/badge/scikit--learn-1.10-F7931E?style=flat-square&logo=scikit-learn&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-1.18-8CAAE6?style=flat-square&logo=scipy&logoColor=white)
![Veri](https://img.shields.io/badge/Veri-195_%C3%BClke_%C3%97_35_s%C3%BCtun-38BDF8?style=flat-square)
![Algoritma](https://img.shields.io/badge/Algoritma-27_%2B_taban-F472B6?style=flat-square)
![Seviye](https://img.shields.io/badge/Seviye-Ba%C5%9Flang%C4%B1%C3%A7_%E2%86%92_Orta-FBBF24?style=flat-square)

</div>

## 📌 Özet

Bu gün **iki notebook** içeriyor:

1. **`day58_pca_kumeleme_kavram.ipynb` (başlangıç düzeyi):** Temel bileşenler analizini (PCA) ve PCA'dan sonra kümelemeyi **"fener, bulut ve duvardaki gölge"** benzetmesiyle, formüle boğulmadan anlatır. Atlas fikri (*ölçekle → sıkıştır → grupla → adlandır → haritala*), çok boyutun iki sorunu (tekrar eden bilgi ve **boyut laneti**), **ölçeklemenin** gücü (ham veride PC1'in %99,9'u tek göstergeden), **gölge** ve **fotoğraf açısı** animasyonları, Kaiser / %80 / kırık çubuk / **paralel analiz** ile kaç bileşen, Türkiye'yi iki sayıdan geri kurmak, **yükler ve biplot** ile eksenlere ad vermek, PCA uzayında **canlı K-Means**, kaç küme, **ham mı PCA mı** (aynı cetvelle dürüst karşılaştırma), sızıntısız boru hattıyla **yeni ülke** atamak ve atlasın doğuşu. 6 animasyon, 9 diyagram.
2. **`day58_pca_kumeleme_ulke_projesi.ipynb` (uçtan uca proje):** Kaggle **Global Country Information Dataset 2023** ile bir kalkınma fonu için **ülke kalkınma atlası** ve program önerisi. Veri kalitesi **karar defteri**, kilitli test seti, sızıntısız boru hattı (log + işaretli log → standart ölçek → KNN doldurma), ön işleme ve uzay deneyleri, **önceden yazılmış beş kural** (Kural 0: paralel analiz), **27 kümeleme algoritması + rastgele taban** (PCA'lı, PCA'sız, Kernel PCA ve faktör analizi uzay varyantları dahil), **PCA uzayı silüet şişmesi** tuzağı, bootstrap + tohum kararlılığı, 72 ayarlık tarama, segment kimliği (dünya haritası, profil ısı haritası, vekil karar ağacı, 3B animasyon), test denetimi, **Dünya Bankası FY2024 gelir grubuyla** bağımsız doğrulama, tema paketleri ve **öncelik kısa listesi**, bölge adaleti, eksik veri adaleti, özellik duyarlılığı, sınırdaki / sıra dışı ülkeler, model kaydı ve **ayrı süreçte** yükleme testi.

👉 Ders notları: [`day58_pca_kumeleme_kavram.ipynb`](day58_pca_kumeleme_kavram.ipynb) · [`day58_pca_kumeleme_ulke_projesi.ipynb`](day58_pca_kumeleme_ulke_projesi.ipynb)

<p align="center">
  <img src="assets/diyagram_atlas_hatti.svg" width="100%" alt="Atlas hattı: ölçekle, sıkıştır, grupla, adlandır, haritala">
</p>

## 🧾 Veri Hakkında

**Kaggle "Global Country Information Dataset 2023"** (Elgiriyewithana, 2023): 195 ülke × 35 sütun (nüfus ve sağlık, eğitim, ekonomi ve kamu maliyesi, çevre ve mekân göstergeleri). Toplam büyüklükler (GSYH, nüfus, CO₂, kentli nüfus) **kişi başına / orana** çevrildi; modelde **19 gösterge** kullanıldı.

> Çalışma ortamında Kaggle'a doğrudan erişim kapalıydı. Veri dosyası **dört bağımsız GitHub aynasından** indirildi; dört kopyanın 195 × 35 boyutunda ve **sayısal olarak hücre hücre aynı** olduğu doğrulandı. **Veri uydurma değildir.**

- Göstergelerinin %30'undan fazlası eksik **9 ülke** (Vatikan, Filistin, Nauru, Kuzey Makedonya, Esvatini, Monako, Tuvalu, Lihtenştayn, Andorra) kümelemeye alınmadı ve sonda ayrıca değerlendirildi; **186 ülke** modellendi (eğitim 148 / test 38). Kalan eksik hücre oranı %1,8.
- İki **dış bilgi** kümelemede **kullanılmaz**: **Dünya Bankası FY2024 gelir grubu** (yalnızca dış doğrulama) ve **Dünya Bankası bölgesi** (yalnızca adalet denetimi). İkisi de iki bağımsız aynadan alınıp karşılaştırıldı ve `kalkinma_yardimci.py` içine gömüldü.
- Dünya haritaları, Natural Earth 1:110m sınırlarından (kamu malı) sadeleştirilmiş `dunya_sinirlari.json` ile yalnızca `matplotlib` kullanılarak çizilir.

## 📊 Öne Çıkan Sonuçlar

> Tüm sayılar notebook'ta çalıştırılmış hücre çıktılarıdır (`RANDOM_STATE = 42`). Tüm ölçütler **aynı cetvelle**, 19 boyutlu standart uzayda hesaplanır.

| Bulgu | Sonuç |
|:--|:--|
| Ön işleme | Ham veride PC1'in neredeyse tamamını kişi başı GSYH taşıyor; log + standart ölçekten sonra 19 gösterge söz hakkını paylaşıyor |
| Kaç bileşen? (Kural 0) | **Paralel analiz 2 bileşen** (%55,7 varyans; PC1 *kalkınma ekseni* %45,0, PC2 *işgücü ve doğa ekseni* %10,6). Aynı veride Kaiser 5, %80 kuralı 6, kırık çubuk 1 diyor |
| Kaç segment? (Kural 1) | Silüet, DB ve CH tek başına **k = 2** diyor; kural (bootstrap ARI ≥ 0,70, en küçük segment ≥ %8, k ≥ 3) **K = 3** seçti |
| Büyük yarış (Kural 2) | 27 algoritmanın **21'i** uygun; bileşik sırada lider **K-Means · ham 19 boyut (PCA'sız)**, ardından GMM (tam), K-Medyan ve K-Medoids; rastgele taban silüet −0,018 |
| İki tuzak | En yüksek silüet **HDBSCAN** (0,323) ama 2 segment ve ülkelerin **%22'si gürültü** → uygun değil. Silüeti PCA uzayında ölçmek değerleri ortalama **+0,214** (en çok +0,539) şişiriyor |
| Final model (Kural 3) | 72 ayar içinden **K-Means · ham 19** (PCA'sız): silüet eğitim **0,182** / test **0,148**, kararlılık (bootstrap ARI) 0,892; PCA 6 bileşenli K-Means ile ARI 0,94 |
| Test | Segment payları farksız (p = 0,93), testte sıfırdan kurulan modelle uyum **ARI 0,641**, vekil ağaç sadakati eğitim %93,9 / test %81,6 (en önemli sorular CO₂ ve bebek ölümü) |
| Segmentler (186 ülke) | 🆘 Temel İhtiyaç (54) · 🌱 Geçiş (68) · 🏙️ İleri Kalkınmış (64) |
| Dünya Bankası doğrulaması | Segment × gelir grubu **Cramér V 0,69**; PC1 ile gelir sırası **ρ = 0,88**; düşük gelirli ülkelerin %92'si Temel İhtiyaç, yüksek gelirlilerin %88'i İleri Kalkınmış segmentinde |
| Paketler (Kural 4) | Temel İhtiyaç → **Sağlık + Eğitim** (ihtiyaç 1,01 ve 0,57) · Geçiş → **Ekonomi ve kamu maliyesi** (eşik aşılmıyor, en yüksek tema 0,11) · İleri Kalkınmış → **İklim ve çevre** (0,51) |
| Kısa liste | Somali, Çad, Orta Afrika Cumhuriyeti, Güney Sudan, Nijer, Sierra Leone, Nijerya, Mali, Burundi, Kongo DC: hepsi uygun algoritmaların **en az %95'inde** Temel İhtiyaç |
| Adalet | Bölge × segment Cramér V 0,65 (bölge kullanılmadı); medyan doldurmaya geçince 7 ülkenin segmenti değişiyor; 28 sınırdaki (Türkiye dahil, silüet −0,04), 6 sıra dışı ülke |
| Kayıt | `joblib` paketi ayrı bir Python sürecinde yüklendi: segmentler birebir aynı, PC1 farkı 0,0 |

<p align="center">
  <img src="outputs/figures/20_segmentler_3b.gif" width="70%" alt="Üç segment, üç bileşenli uzayda dönerken">
</p>

## 🧪 Dürüst Bulgular

- **PCA final modelde yok.** Kurallar sonuçlardan önce yazıldı ve aynı cetvelle ölçülünce PCA'sız K-Means birinci çıktı. PCA'nın kazancı modelin içinde değil, **anlatımda**: eksenlere ad vermek, haritayı iki boyutta göstermek ve segmentleri yorumlamak.
- Paralel analiz eğitim setinde **2**, 186 ülkenin tamamında **3** bileşen veriyor (PC3 özdeğeri eşiğin hemen üstünde: 1,52'ye karşı 1,46). Bileşen sayısı sınırda bir karardır.
- K = 3'ün kararlılığı eşiğin yalnızca biraz üstünde; 148 ülkelik veride kararlılık ölçümünün kendisi de gürültülüdür.
- Geçiş segmentinde hiçbir tema ihtiyacı +0,5 eşiğini aşmıyor; önerilen ekonomi paketi bir **yedek karardır** ve dikkatle okunmalıdır.
- Kısa liste, alternatif bir ihtiyaç endeksiyle yalnızca **4/10** örtüşüyor; endeks ağırlıkları bir **varsayımdır**. Nüfus ve sağlık teması çıkarılınca segmentler belirgin biçimde değişiyor (ARI 0,40).
- Vekil karar ağacı testte %81,6 sadık; kurallar **anlatım** içindir, resmî atama final modelle yapılır.

## 📁 Dosyalar

```text
day58/
├── 29-world-data-2023.csv               # veri (Kaggle Global Country Information Dataset 2023, 195 ülke × 35 sütun)
├── dunya_sinirlari.json                 # Natural Earth 1:110m sınırları (sadeleştirilmiş, yalnızca harita çizimi için)
├── kalkinma_yardimci.py                 # veri okuma, gösterge üretimi, Türkçe adlar, Dünya Bankası FY2024, harita,
│                                        # GostergeDonusturucu, K-Medoids, K-Medyan, Bulanık C, DIANA, segment_ata()
├── day58_pca_kumeleme_kavram.ipynb
├── day58_pca_kumeleme_ulke_projesi.ipynb
├── requirements.txt
├── assets/                              # animasyonlu SVG: hero, yol haritası, bölüm bantları, etiketler, 12 diyagram
└── outputs/
    ├── figures/                         # PNG grafikler ve GIF animasyonlar (10 GIF)
    ├── reports/                         # CSV raporları (kalite, bileşen, k seçimi, yarış, kararlılık, ayar, profil,
    │                                    # Dünya Bankası, paket, öncelik, adalet, sınırdakiler…)
    └── model/                           # joblib model, meta.json, örnek ülkeler
```

## 📚 Kaynakça (özet)

Tam liste notebook'ların sonundadır. Dolaylı atıf örnekleri: *Temel bileşenler analizinin kökeni Pearson'ın "en iyi uyan doğru ve düzlemler" çalışmasına dayanır (Pearson, 1901; Jolliffe ve Cadima, 2016'dan aktarma). "Özdeğeri 1'den büyük bileşenleri tut" kuralı bileşen sayısını çoğu zaman fazla tahmin eder (Kaiser, 1960; Peres-Neto ve ark., 2005'ten aktarma).*

- Ding, C., & He, X. (2004). K-means clustering via principal component analysis. In *Proceedings of the Twenty-First International Conference on Machine Learning* (p. 29). ACM. https://doi.org/10.1145/1015330.1015408
- Elgiriyewithana, N. (2023). *Global country information dataset 2023* [Data set]. Kaggle. https://www.kaggle.com/datasets/nelgiriyewithana/countries-of-the-world-2023
- Greenacre, M., Groenen, P. J. F., Hastie, T., D'Enza, A. I., Markos, A., & Tuzhilina, E. (2022). Principal component analysis. *Nature Reviews Methods Primers, 2*, 100. https://doi.org/10.1038/s43586-022-00184-w
- Horn, J. L. (1965). A rationale and test for the number of factors in factor analysis. *Psychometrika, 30*(2), 179–185. https://doi.org/10.1007/BF02289447
- Ikotun, A. M., Ezugwu, A. E., Abualigah, L., Abuhaija, B., & Heming, J. (2023). K-means clustering algorithms: A comprehensive review, variants analysis, and advances in the era of big data. *Information Sciences, 622*, 178–210. https://doi.org/10.1016/j.ins.2022.11.139
- Jolliffe, I. T., & Cadima, J. (2016). Principal component analysis: A review and recent developments. *Philosophical Transactions of the Royal Society A, 374*(2065), 20150202. https://doi.org/10.1098/rsta.2015.0202
- Kaiser, H. F. (1960). The application of electronic computers to factor analysis. *Educational and Psychological Measurement, 20*(1), 141–151. https://doi.org/10.1177/001316446002000116
- Pearson, K. (1901). On lines and planes of closest fit to systems of points in space. *The London, Edinburgh, and Dublin Philosophical Magazine and Journal of Science, 2*(11), 559–572. https://doi.org/10.1080/14786440109462720
- Peres-Neto, P. R., Jackson, D. A., & Somers, K. M. (2005). How many principal components? Stopping rules for determining the number of non-trivial axes revisited. *Computational Statistics & Data Analysis, 49*(4), 974–997. https://doi.org/10.1016/j.csda.2004.06.015
- Yeung, K. Y., & Ruzzo, W. L. (2001). Principal component analysis for clustering gene expression data. *Bioinformatics, 17*(9), 763–774. https://doi.org/10.1093/bioinformatics/17.9.763
