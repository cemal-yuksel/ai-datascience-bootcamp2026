"""
Gün 58 · PCA + kümeleme — küresel ülke verisi yardımcı modülü
=============================================================

Bu dosya iki notebook tarafından da kullanılır ve kaydedilen modelin başka bir
Python sürecinde yüklenebilmesi için elle yazılmış dönüştürücü ve kümeleyicileri barındırır.

İçerik
------
- veri_oku()            : Kaggle "Global Country Information Dataset 2023" dosyasını okur, metin hâlindeki
                          sayıları ($, %, binlik virgül) temizler, bozuk yazılmış ülke adını düzeltir,
                          Türkçe ad + ISO3 kodu + Dünya Bankası bölgesi ve gelir grubunu (FY2024) ekler
- gosterge_uret()       : modelde kullanılan 19 göstergeyi üretir (kişi başı GSYH, kişi başı CO₂, kentleşme…)
- GostergeDonusturucu   : çarpık göstergelere log(1+x), enflasyona işaretli log uygulayan dönüştürücü
- dunya_haritasi()      : Natural Earth sınırlarıyla (dunya_sinirlari.json) yalnızca matplotlib ile harita
- KMedoids, KMedyan,
  BulanikCOrtalama, DIANA,
  RastgeleTaban         : scikit-learn'de olmayan kümeleyiciler (elle yazıldı)
- MerkezAtayici         : predict() yöntemi olmayan kümeleyicilere "yeni ülkeyi en yakın segment
                          merkezine ata" yeteneği kazandırır
- segment_ata()         : kaydedilmiş modeli yükleyip ham ülke kayıtlarına segment atar
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist, pdist, squareform
from sklearn.base import BaseEstimator, ClusterMixin, TransformerMixin, clone

KLASOR = Path(__file__).resolve().parent
VERI_YOLU = KLASOR / "29-world-data-2023.csv"
HARITA_YOLU = KLASOR / "dunya_sinirlari.json"
MODEL_YOLU = KLASOR / "outputs" / "model" / "kalkinma_atlasi_model.joblib"

# ── Modelde kullanılan 19 gösterge (Türkçe ad → birim) ──────────────────────
BIRIM = {
    "Doğum hızı": "‰ (1000 kişide)",
    "Doğurganlık": "çocuk / kadın",
    "Bebek ölümü": "‰ (1000 doğumda)",
    "Yaşam beklentisi": "yıl",
    "Anne ölümü": "100 bin doğumda",
    "Hekim / 1000 kişi": "hekim",
    "Cepten sağlık harcaması": "% (sağlık harcamasının)",
    "İlkokul okullaşma": "% (brüt)",
    "Yükseköğretim okullaşma": "% (brüt)",
    "Kişi başı GSYH": "$ / kişi",
    "Kişi başı CO₂": "ton / kişi",
    "Kentleşme": "% (nüfusun)",
    "İşgücüne katılım": "% (yetişkinlerin)",
    "İşsizlik": "%",
    "Vergi geliri": "% (GSYH'nin)",
    "Enflasyon": "% (TÜFE değişimi)",
    "Tarım arazisi": "% (yüzölçümünün)",
    "Orman alanı": "% (yüzölçümünün)",
    "Nüfus yoğunluğu": "kişi / km²",
}
OZELLIKLER = list(BIRIM)
# Tema grupları: profil yorumu ve iş analizi için (kümelemede tema bilgisi kullanılmaz)
TEMA = {
    "Nüfus ve sağlık": ["Doğum hızı", "Doğurganlık", "Bebek ölümü", "Yaşam beklentisi", "Anne ölümü",
                          "Hekim / 1000 kişi", "Cepten sağlık harcaması"],
    "Eğitim": ["İlkokul okullaşma", "Yükseköğretim okullaşma"],
    "Ekonomi ve kamu": ["Kişi başı GSYH", "Kentleşme", "İşgücüne katılım", "İşsizlik", "Vergi geliri", "Enflasyon"],
    "Çevre ve mekân": ["Kişi başı CO₂", "Tarım arazisi", "Orman alanı", "Nüfus yoğunluğu"],
}
# Sağa çarpık, yalnızca pozitif değer alan göstergeler → log(1+x)
LOG_SUTUNLARI = ["Doğum hızı", "Doğurganlık", "Bebek ölümü", "Anne ölümü", "Hekim / 1000 kişi",
                 "Yükseköğretim okullaşma", "Kişi başı GSYH", "Kişi başı CO₂", "Nüfus yoğunluğu"]
# Negatif değer alabilen çarpık gösterge → işaretli log: sign(x)·log(1+|x|)
ISARETLI_LOG_SUTUNLARI = ["Enflasyon"]

GELIR_TR = {"D": "Düşük gelir", "AO": "Alt-orta gelir", "UO": "Üst-orta gelir", "Y": "Yüksek gelir"}
GELIR_SIRA = ["Düşük gelir", "Alt-orta gelir", "Üst-orta gelir", "Yüksek gelir"]
BOLGE_TR = {"EAP": "Doğu Asya ve Pasifik", "ECA": "Avrupa ve Orta Asya", "LAC": "Latin Amerika ve Karayipler",
            "MENA": "Orta Doğu ve Kuzey Afrika", "NA": "Kuzey Amerika", "SA": "Güney Asya",
            "SSA": "Sahra Altı Afrika"}

# ── Ülke bilgisi: veri setindeki ad → (Türkçe ad, ISO3, Dünya Bankası bölgesi, gelir grubu FY2024) ─────────────
# Bölge ve gelir grubu: Dünya Bankası "World Bank Country and Lending Groups", FY2024 (Temmuz 2023, 2022 GNI'ye göre).
# Bu iki bilgi kümelemede KULLANILMAZ: bölge yalnızca adalet denetimi, gelir grubu yalnızca dış doğrulama içindir.
# Vatikan Dünya Bankası üyesi değildir; Venezuela FY2024'te sınıflandırılmamıştır (veri yokluğu).
ULKE_BILGI = {
    "Afghanistan": ("Afganistan", "AFG", "SA", "D"), "Albania": ("Arnavutluk", "ALB", "ECA", "UO"),
    "Algeria": ("Cezayir", "DZA", "MENA", "AO"), "Andorra": ("Andorra", "AND", "ECA", "Y"),
    "Angola": ("Angola", "AGO", "SSA", "AO"), "Antigua and Barbuda": ("Antigua ve Barbuda", "ATG", "LAC", "Y"),
    "Argentina": ("Arjantin", "ARG", "LAC", "UO"), "Armenia": ("Ermenistan", "ARM", "ECA", "UO"),
    "Australia": ("Avustralya", "AUS", "EAP", "Y"), "Austria": ("Avusturya", "AUT", "ECA", "Y"),
    "Azerbaijan": ("Azerbaycan", "AZE", "ECA", "UO"), "The Bahamas": ("Bahamalar", "BHS", "LAC", "Y"),
    "Bahrain": ("Bahreyn", "BHR", "MENA", "Y"), "Bangladesh": ("Bangladeş", "BGD", "SA", "AO"),
    "Barbados": ("Barbados", "BRB", "LAC", "Y"), "Belarus": ("Belarus", "BLR", "ECA", "UO"),
    "Belgium": ("Belçika", "BEL", "ECA", "Y"), "Belize": ("Belize", "BLZ", "LAC", "UO"),
    "Benin": ("Benin", "BEN", "SSA", "AO"), "Bhutan": ("Butan", "BTN", "SA", "AO"),
    "Bolivia": ("Bolivya", "BOL", "LAC", "AO"), "Bosnia and Herzegovina": ("Bosna-Hersek", "BIH", "ECA", "UO"),
    "Botswana": ("Botsvana", "BWA", "SSA", "UO"), "Brazil": ("Brezilya", "BRA", "LAC", "UO"),
    "Brunei": ("Brunei", "BRN", "EAP", "Y"), "Bulgaria": ("Bulgaristan", "BGR", "ECA", "UO"),
    "Burkina Faso": ("Burkina Faso", "BFA", "SSA", "D"), "Burundi": ("Burundi", "BDI", "SSA", "D"),
    "Ivory Coast": ("Fildişi Sahili", "CIV", "SSA", "AO"), "Cape Verde": ("Yeşil Burun Adaları", "CPV", "SSA", "AO"),
    "Cambodia": ("Kamboçya", "KHM", "EAP", "AO"), "Cameroon": ("Kamerun", "CMR", "SSA", "AO"),
    "Canada": ("Kanada", "CAN", "NA", "Y"), "Central African Republic": ("Orta Afrika Cumhuriyeti", "CAF", "SSA", "D"),
    "Chad": ("Çad", "TCD", "SSA", "D"), "Chile": ("Şili", "CHL", "LAC", "Y"), "China": ("Çin", "CHN", "EAP", "UO"),
    "Colombia": ("Kolombiya", "COL", "LAC", "UO"), "Comoros": ("Komorlar", "COM", "SSA", "AO"),
    "Republic of the Congo": ("Kongo Cumhuriyeti", "COG", "SSA", "AO"), "Costa Rica": ("Kosta Rika", "CRI", "LAC", "UO"),
    "Croatia": ("Hırvatistan", "HRV", "ECA", "Y"), "Cuba": ("Küba", "CUB", "LAC", "UO"),
    "Cyprus": ("Kıbrıs", "CYP", "ECA", "Y"), "Czech Republic": ("Çekya", "CZE", "ECA", "Y"),
    "Democratic Republic of the Congo": ("Kongo Demokratik Cumhuriyeti", "COD", "SSA", "D"),
    "Denmark": ("Danimarka", "DNK", "ECA", "Y"), "Djibouti": ("Cibuti", "DJI", "MENA", "AO"),
    "Dominica": ("Dominika", "DMA", "LAC", "UO"), "Dominican Republic": ("Dominik Cumhuriyeti", "DOM", "LAC", "UO"),
    "Ecuador": ("Ekvador", "ECU", "LAC", "UO"), "Egypt": ("Mısır", "EGY", "MENA", "AO"),
    "El Salvador": ("El Salvador", "SLV", "LAC", "UO"), "Equatorial Guinea": ("Ekvator Ginesi", "GNQ", "SSA", "UO"),
    "Eritrea": ("Eritre", "ERI", "SSA", "D"), "Estonia": ("Estonya", "EST", "ECA", "Y"),
    "Eswatini": ("Esvatini", "SWZ", "SSA", "AO"), "Ethiopia": ("Etiyopya", "ETH", "SSA", "D"),
    "Fiji": ("Fiji", "FJI", "EAP", "UO"), "Finland": ("Finlandiya", "FIN", "ECA", "Y"),
    "France": ("Fransa", "FRA", "ECA", "Y"), "Gabon": ("Gabon", "GAB", "SSA", "UO"),
    "The Gambia": ("Gambiya", "GMB", "SSA", "D"), "Georgia": ("Gürcistan", "GEO", "ECA", "UO"),
    "Germany": ("Almanya", "DEU", "ECA", "Y"), "Ghana": ("Gana", "GHA", "SSA", "AO"),
    "Greece": ("Yunanistan", "GRC", "ECA", "Y"), "Grenada": ("Grenada", "GRD", "LAC", "UO"),
    "Guatemala": ("Guatemala", "GTM", "LAC", "UO"), "Guinea": ("Gine", "GIN", "SSA", "AO"),
    "Guinea-Bissau": ("Gine-Bissau", "GNB", "SSA", "D"), "Guyana": ("Guyana", "GUY", "LAC", "Y"),
    "Haiti": ("Haiti", "HTI", "LAC", "AO"), "Vatican City": ("Vatikan", "VAT", "ECA", None),
    "Honduras": ("Honduras", "HND", "LAC", "AO"), "Hungary": ("Macaristan", "HUN", "ECA", "Y"),
    "Iceland": ("İzlanda", "ISL", "ECA", "Y"), "India": ("Hindistan", "IND", "SA", "AO"),
    "Indonesia": ("Endonezya", "IDN", "EAP", "UO"), "Iran": ("İran", "IRN", "MENA", "AO"),
    "Iraq": ("Irak", "IRQ", "MENA", "UO"), "Republic of Ireland": ("İrlanda", "IRL", "ECA", "Y"),
    "Israel": ("İsrail", "ISR", "MENA", "Y"), "Italy": ("İtalya", "ITA", "ECA", "Y"),
    "Jamaica": ("Jamaika", "JAM", "LAC", "UO"), "Japan": ("Japonya", "JPN", "EAP", "Y"),
    "Jordan": ("Ürdün", "JOR", "MENA", "AO"), "Kazakhstan": ("Kazakistan", "KAZ", "ECA", "UO"),
    "Kenya": ("Kenya", "KEN", "SSA", "AO"), "Kiribati": ("Kiribati", "KIR", "EAP", "AO"),
    "Kuwait": ("Kuveyt", "KWT", "MENA", "Y"), "Kyrgyzstan": ("Kırgızistan", "KGZ", "ECA", "AO"),
    "Laos": ("Laos", "LAO", "EAP", "AO"), "Latvia": ("Letonya", "LVA", "ECA", "Y"),
    "Lebanon": ("Lübnan", "LBN", "MENA", "AO"), "Lesotho": ("Lesotho", "LSO", "SSA", "AO"),
    "Liberia": ("Liberya", "LBR", "SSA", "D"), "Libya": ("Libya", "LBY", "MENA", "UO"),
    "Liechtenstein": ("Lihtenştayn", "LIE", "ECA", "Y"), "Lithuania": ("Litvanya", "LTU", "ECA", "Y"),
    "Luxembourg": ("Lüksemburg", "LUX", "ECA", "Y"), "Madagascar": ("Madagaskar", "MDG", "SSA", "D"),
    "Malawi": ("Malavi", "MWI", "SSA", "D"), "Malaysia": ("Malezya", "MYS", "EAP", "UO"),
    "Maldives": ("Maldivler", "MDV", "SA", "UO"), "Mali": ("Mali", "MLI", "SSA", "D"),
    "Malta": ("Malta", "MLT", "MENA", "Y"), "Marshall Islands": ("Marshall Adaları", "MHL", "EAP", "UO"),
    "Mauritania": ("Moritanya", "MRT", "SSA", "AO"), "Mauritius": ("Mauritius", "MUS", "SSA", "UO"),
    "Mexico": ("Meksika", "MEX", "LAC", "UO"), "Federated States of Micronesia": ("Mikronezya", "FSM", "EAP", "AO"),
    "Moldova": ("Moldova", "MDA", "ECA", "UO"), "Monaco": ("Monako", "MCO", "ECA", "Y"),
    "Mongolia": ("Moğolistan", "MNG", "EAP", "AO"), "Montenegro": ("Karadağ", "MNE", "ECA", "UO"),
    "Morocco": ("Fas", "MAR", "MENA", "AO"), "Mozambique": ("Mozambik", "MOZ", "SSA", "D"),
    "Myanmar": ("Myanmar", "MMR", "EAP", "AO"), "Namibia": ("Namibya", "NAM", "SSA", "UO"),
    "Nauru": ("Nauru", "NRU", "EAP", "Y"), "Nepal": ("Nepal", "NPL", "SA", "AO"),
    "Netherlands": ("Hollanda", "NLD", "ECA", "Y"), "New Zealand": ("Yeni Zelanda", "NZL", "EAP", "Y"),
    "Nicaragua": ("Nikaragua", "NIC", "LAC", "AO"), "Niger": ("Nijer", "NER", "SSA", "D"),
    "Nigeria": ("Nijerya", "NGA", "SSA", "AO"), "North Korea": ("Kuzey Kore", "PRK", "EAP", "D"),
    "North Macedonia": ("Kuzey Makedonya", "MKD", "ECA", "UO"), "Norway": ("Norveç", "NOR", "ECA", "Y"),
    "Oman": ("Umman", "OMN", "MENA", "Y"), "Pakistan": ("Pakistan", "PAK", "SA", "AO"),
    "Palau": ("Palau", "PLW", "EAP", "UO"), "Palestinian National Authority": ("Filistin", "PSE", "MENA", "UO"),
    "Panama": ("Panama", "PAN", "LAC", "Y"), "Papua New Guinea": ("Papua Yeni Gine", "PNG", "EAP", "AO"),
    "Paraguay": ("Paraguay", "PRY", "LAC", "UO"), "Peru": ("Peru", "PER", "LAC", "UO"),
    "Philippines": ("Filipinler", "PHL", "EAP", "AO"), "Poland": ("Polonya", "POL", "ECA", "Y"),
    "Portugal": ("Portekiz", "PRT", "ECA", "Y"), "Qatar": ("Katar", "QAT", "MENA", "Y"),
    "Romania": ("Romanya", "ROU", "ECA", "Y"), "Russia": ("Rusya", "RUS", "ECA", "UO"),
    "Rwanda": ("Ruanda", "RWA", "SSA", "D"), "Saint Kitts and Nevis": ("Saint Kitts ve Nevis", "KNA", "LAC", "Y"),
    "Saint Lucia": ("Saint Lucia", "LCA", "LAC", "UO"),
    "Saint Vincent and the Grenadines": ("Saint Vincent ve Grenadinler", "VCT", "LAC", "UO"),
    "Samoa": ("Samoa", "WSM", "EAP", "AO"), "San Marino": ("San Marino", "SMR", "ECA", "Y"),
    "São Tomé and Príncipe": ("São Tomé ve Príncipe", "STP", "SSA", "AO"),
    "Saudi Arabia": ("Suudi Arabistan", "SAU", "MENA", "Y"), "Senegal": ("Senegal", "SEN", "SSA", "AO"),
    "Serbia": ("Sırbistan", "SRB", "ECA", "UO"), "Seychelles": ("Seyşeller", "SYC", "SSA", "Y"),
    "Sierra Leone": ("Sierra Leone", "SLE", "SSA", "D"), "Singapore": ("Singapur", "SGP", "EAP", "Y"),
    "Slovakia": ("Slovakya", "SVK", "ECA", "Y"), "Slovenia": ("Slovenya", "SVN", "ECA", "Y"),
    "Solomon Islands": ("Solomon Adaları", "SLB", "EAP", "AO"), "Somalia": ("Somali", "SOM", "SSA", "D"),
    "South Africa": ("Güney Afrika", "ZAF", "SSA", "UO"), "South Korea": ("Güney Kore", "KOR", "EAP", "Y"),
    "South Sudan": ("Güney Sudan", "SSD", "SSA", "D"), "Spain": ("İspanya", "ESP", "ECA", "Y"),
    "Sri Lanka": ("Sri Lanka", "LKA", "SA", "AO"), "Sudan": ("Sudan", "SDN", "SSA", "D"),
    "Suriname": ("Surinam", "SUR", "LAC", "UO"), "Sweden": ("İsveç", "SWE", "ECA", "Y"),
    "Switzerland": ("İsviçre", "CHE", "ECA", "Y"), "Syria": ("Suriye", "SYR", "MENA", "D"),
    "Tajikistan": ("Tacikistan", "TJK", "ECA", "AO"), "Tanzania": ("Tanzanya", "TZA", "SSA", "AO"),
    "Thailand": ("Tayland", "THA", "EAP", "UO"), "East Timor": ("Doğu Timor", "TLS", "EAP", "AO"),
    "Togo": ("Togo", "TGO", "SSA", "D"), "Tonga": ("Tonga", "TON", "EAP", "UO"),
    "Trinidad and Tobago": ("Trinidad ve Tobago", "TTO", "LAC", "Y"), "Tunisia": ("Tunus", "TUN", "MENA", "AO"),
    "Turkey": ("Türkiye", "TUR", "ECA", "UO"), "Turkmenistan": ("Türkmenistan", "TKM", "ECA", "UO"),
    "Tuvalu": ("Tuvalu", "TUV", "EAP", "UO"), "Uganda": ("Uganda", "UGA", "SSA", "D"),
    "Ukraine": ("Ukrayna", "UKR", "ECA", "AO"), "United Arab Emirates": ("Birleşik Arap Emirlikleri", "ARE", "MENA", "Y"),
    "United Kingdom": ("Birleşik Krallık", "GBR", "ECA", "Y"), "United States": ("ABD", "USA", "NA", "Y"),
    "Uruguay": ("Uruguay", "URY", "LAC", "Y"), "Uzbekistan": ("Özbekistan", "UZB", "ECA", "AO"),
    "Vanuatu": ("Vanuatu", "VUT", "EAP", "AO"), "Venezuela": ("Venezuela", "VEN", "LAC", None),
    "Vietnam": ("Vietnam", "VNM", "EAP", "AO"), "Yemen": ("Yemen", "YEM", "MENA", "D"),
    "Zambia": ("Zambiya", "ZMB", "SSA", "AO"), "Zimbabwe": ("Zimbabve", "ZWE", "SSA", "AO"),
}

# Natural Earth'te adı farklı yazılan ülkeler (veri setindeki ad → haritadaki ad)
NE_AD = {"The Bahamas": "Bahamas", "Ivory Coast": "Côte d'Ivoire", "Republic of the Congo": "Congo",
         "Czech Republic": "Czechia", "Democratic Republic of the Congo": "Dem. Rep. Congo",
         "Bosnia and Herzegovina": "Bosnia and Herz.", "Central African Republic": "Central African Rep.",
         "Dominican Republic": "Dominican Rep.", "Equatorial Guinea": "Eq. Guinea", "Eswatini": "eSwatini",
         "The Gambia": "Gambia", "Republic of Ireland": "Ireland", "Palestinian National Authority": "Palestine",
         "Solomon Islands": "Solomon Is.", "South Sudan": "S. Sudan", "East Timor": "Timor-Leste",
         "United States": "United States of America"}


def _sayi(s: pd.Series) -> pd.Series:
    """'$19,101,353,833 ', '58.10%', '652,230' gibi metinleri sayıya çevirir; çevrilemeyen → NaN."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    return pd.to_numeric(s.astype(str).str.replace(r"[\$,%\s]", "", regex=True), errors="coerce")


def veri_oku(yol: str | Path = VERI_YOLU) -> pd.DataFrame:
    """Ham CSV'yi okur; sayıları temizler, bozuk ülke adını düzeltir, Türkçe ad + kod + bölge + gelir grubu ekler.

    Ham dosyada bir sütun adı satır sonu içerir ('Density\\n(P/Km2)') ve São Tomé ve Príncipe'nin adı
    kodlama hatasıyla 'S�����…' olarak yazılmıştır. Şehir sütunlarındaki benzer bozulmalar modelde kullanılmaz.
    """
    ham = pd.read_csv(yol)
    ham.columns = [c.replace("\n", " ").strip() for c in ham.columns]
    ham["Country"] = ham["Country"].where(~ham["Country"].str.startswith("S�"), "São Tomé and Príncipe")
    metin = ["Country", "Abbreviation", "Capital/Major City", "Currency-Code", "Largest city", "Official language"]
    d = ham.copy()
    for c in d.columns:
        if c not in metin:
            d[c] = _sayi(d[c])
    bilgi = d["Country"].map(ULKE_BILGI)
    d.insert(0, "Ülke", bilgi.str[0])
    d.insert(1, "ISO3", bilgi.str[1])
    d["Bölge (DB)"] = bilgi.str[2].map(BOLGE_TR)
    d["Gelir grubu (DB FY2024)"] = bilgi.str[3].map(GELIR_TR)
    return d.rename(columns={"Country": "Ülke (EN)"})


def gosterge_uret(d: pd.DataFrame) -> pd.DataFrame:
    """Ham sütunlardan modelin 19 göstergesini üretir (satır bazlı işlem: veriden istatistik öğrenmez).

    Türetilenler: kişi başı GSYH = GSYH / nüfus; kişi başı CO₂ (ton) = CO₂ (kiloton) × 1000 / nüfus;
    kentleşme (%) = kentli nüfus / nüfus × 100. Toplam GSYH, nüfus ve yüzölçümü 'büyüklük' ölçer, 'gelişmişlik'
    değil; bu yüzden kişi başına çevrilir.
    """
    nufus = d["Population"]
    g = pd.DataFrame(index=d.index)
    g["Doğum hızı"] = d["Birth Rate"]
    g["Doğurganlık"] = d["Fertility Rate"]
    g["Bebek ölümü"] = d["Infant mortality"]
    g["Yaşam beklentisi"] = d["Life expectancy"]
    g["Anne ölümü"] = d["Maternal mortality ratio"]
    g["Hekim / 1000 kişi"] = d["Physicians per thousand"]
    g["Cepten sağlık harcaması"] = d["Out of pocket health expenditure"]
    g["İlkokul okullaşma"] = d["Gross primary education enrollment (%)"]
    g["Yükseköğretim okullaşma"] = d["Gross tertiary education enrollment (%)"]
    g["Kişi başı GSYH"] = d["GDP"] / nufus
    g["Kişi başı CO₂"] = d["Co2-Emissions"] * 1000 / nufus
    g["Kentleşme"] = d["Urban_population"] / nufus * 100
    g["İşgücüne katılım"] = d["Population: Labor force participation (%)"]
    g["İşsizlik"] = d["Unemployment rate"]
    g["Vergi geliri"] = d["Tax revenue (%)"]
    g["Enflasyon"] = d["CPI Change (%)"]
    g["Tarım arazisi"] = d["Agricultural Land( %)"]
    g["Orman alanı"] = d["Forested Area (%)"]
    g["Nüfus yoğunluğu"] = d["Density (P/Km2)"]
    return g[OZELLIKLER]


def isaretli_log(x):
    """sign(x)·log(1+|x|): sıfır çevresinde doğrusal, uçlarda logaritmik; negatif enflasyonu da sıkıştırır."""
    x = np.asarray(x, dtype=float)
    return np.sign(x) * np.log1p(np.abs(x))


class GostergeDonusturucu(BaseEstimator, TransformerMixin):
    """Çarpık göstergelere log(1+x), enflasyona işaretli log uygular. NaN'lar NaN kalır (doldurma sonra yapılır).

    Satır bazlıdır; veriden hiçbir istatistik öğrenmez (fit boştur), bu yüzden sızıntı yaratmaz.
    """

    def __init__(self, log_sutunlari=None, isaretli_sutunlar=None, acik=True):
        self.log_sutunlari = log_sutunlari
        self.isaretli_sutunlar = isaretli_sutunlar
        self.acik = acik

    def fit(self, X, y=None):
        X = pd.DataFrame(X)
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        X = pd.DataFrame(X, columns=self.feature_names_in_).astype(float).copy()
        if self.acik:
            for c in (self.log_sutunlari if self.log_sutunlari is not None else LOG_SUTUNLARI):
                if c in X:                       # gösterge alt kümeleriyle (duyarlılık analizi) de çalışsın
                    X[c] = np.log1p(X[c])
            for c in (self.isaretli_sutunlar if self.isaretli_sutunlar is not None else ISARETLI_LOG_SUTUNLARI):
                if c in X:
                    X[c] = isaretli_log(X[c])
        return X

    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.feature_names_in_, dtype=object)


# ── Harita ──────────────────────────────────────────────────────────────────
def dunya_haritasi(ax, renk: dict, konum: dict | None = None, varsayilan="#E5E7EB", kenar="#FFFFFF",
                   kucuk_boy=40, baslik=None):
    """renk: {"Ülke (EN)": renk}. Verideki ülkeler boyanır, diğerleri gri kalır.

    Düşük çözünürlüklü haritada çokgeni olmayan küçük ülkeler, `konum` sözlüğündeki (boylam, enlem)
    noktasına işaretçi olarak çizilir (konum veri setinin enlem/boylam sütunlarından gelir).
    """
    from matplotlib.collections import PolyCollection
    sinir = json.loads(HARITA_YOLU.read_text(encoding="utf-8"))
    ters = {v: k for k, v in NE_AD.items()}
    poligon, boya, cizilen = [], [], set()
    for ne_ad, halkalar in sinir.items():
        veri_ad = ters.get(ne_ad, ne_ad)
        r = renk.get(veri_ad, varsayilan)
        if veri_ad in renk:
            cizilen.add(veri_ad)
        for h in halkalar:
            poligon.append(np.asarray(h)); boya.append(r)
    ax.add_collection(PolyCollection(poligon, facecolors=boya, edgecolors=kenar, linewidths=.35))
    if konum:
        for u, r in renk.items():
            if u not in cizilen and u in konum and np.all(np.isfinite(konum[u])):
                ax.scatter(*konum[u], s=kucuk_boy, color=r, edgecolor="#1F2937", linewidth=.6, zorder=5)
    ax.set_xlim(-180, 190); ax.set_ylim(-58, 84); ax.set_aspect("equal"); ax.axis("off")
    if baslik:
        ax.set_title(baslik)
    return ax


# ── Elle yazılmış kümeleyiciler ─────────────────────────────────────────────
class KMedoids(BaseEstimator, ClusterMixin):
    """K-Medoids (alternatif güncelleme): merkez yerine kümenin gerçek bir üyesini ('temsilci ülke') seçer.

    Ortalama yerine medoid kullandığı için uç değerlere K-Means'ten daha dayanıklıdır.
    """

    def __init__(self, n_clusters=3, n_init=10, max_iter=100, random_state=None):
        self.n_clusters, self.n_init, self.max_iter, self.random_state = n_clusters, n_init, max_iter, random_state

    def fit(self, X, y=None):
        X = np.asarray(X, float); D = squareform(pdist(X)); rng = np.random.default_rng(self.random_state)
        en_iyi = (np.inf, None)
        for _ in range(self.n_init):
            # k-means++ benzeri başlangıç: uzak noktaları seçme olasılığı daha yüksek
            m = [int(rng.integers(len(X)))]
            while len(m) < self.n_clusters:
                d2 = D[:, m].min(1) ** 2
                m.append(int(rng.choice(len(X), p=d2 / d2.sum())))
            m = np.array(m)
            for _ in range(self.max_iter):
                et = D[:, m].argmin(1)
                yeni = m.copy()
                for j in range(self.n_clusters):
                    uye = np.where(et == j)[0]
                    if len(uye):
                        yeni[j] = uye[D[np.ix_(uye, uye)].sum(1).argmin()]
                if np.array_equal(np.sort(yeni), np.sort(m)):
                    break
                m = yeni
            maliyet = D[:, m].min(1).sum()
            if maliyet < en_iyi[0]:
                en_iyi = (maliyet, m)
        self.medoid_indisleri_ = en_iyi[1]
        self.cluster_centers_ = X[self.medoid_indisleri_]
        self.labels_ = self.predict(X)
        self.inertia_ = float(en_iyi[0])
        return self

    def predict(self, X):
        return cdist(np.asarray(X, float), self.cluster_centers_).argmin(1)


class KMedyan(BaseEstimator, ClusterMixin):
    """K-Medyan: Manhattan (L1) uzaklığı ve boyut boyut medyan merkezler. Uç değerlere dayanıklıdır."""

    def __init__(self, n_clusters=3, n_init=10, max_iter=100, random_state=None):
        self.n_clusters, self.n_init, self.max_iter, self.random_state = n_clusters, n_init, max_iter, random_state

    def fit(self, X, y=None):
        X = np.asarray(X, float); rng = np.random.default_rng(self.random_state); en_iyi = (np.inf, None)
        for _ in range(self.n_init):
            C = X[rng.choice(len(X), self.n_clusters, replace=False)].copy()
            for _ in range(self.max_iter):
                et = cdist(X, C, "cityblock").argmin(1)
                yeni = np.array([np.median(X[et == j], 0) if (et == j).any() else C[j] for j in range(self.n_clusters)])
                if np.allclose(yeni, C):
                    break
                C = yeni
            maliyet = cdist(X, C, "cityblock").min(1).sum()
            if maliyet < en_iyi[0]:
                en_iyi = (maliyet, C)
        self.cluster_centers_ = en_iyi[1]
        self.labels_ = self.predict(X)
        return self

    def predict(self, X):
        return cdist(np.asarray(X, float), self.cluster_centers_, "cityblock").argmin(1)


class BulanikCOrtalama(BaseEstimator, ClusterMixin):
    """Bulanık C-Ortalamalar (Fuzzy C-Means): her ülke her kümeye 0–1 arası bir üyelik derecesiyle aittir.

    m (bulanıklık) = 2 klasik seçimdir; etiket, üyeliği en yüksek kümedir.
    """

    def __init__(self, n_clusters=3, m=2.0, max_iter=300, tol=1e-6, random_state=None):
        self.n_clusters, self.m, self.max_iter, self.tol, self.random_state = n_clusters, m, max_iter, tol, random_state

    def _uyelik(self, X, C):
        d = np.fmax(cdist(X, C), 1e-12)
        us = 2.0 / (self.m - 1.0)
        return 1.0 / ((d[:, :, None] / d[:, None, :]) ** us).sum(2)

    def fit(self, X, y=None):
        X = np.asarray(X, float); rng = np.random.default_rng(self.random_state)
        U = rng.dirichlet(np.ones(self.n_clusters), size=len(X))
        for _ in range(self.max_iter):
            W = U ** self.m
            C = (W.T @ X) / W.sum(0)[:, None]
            U_yeni = self._uyelik(X, C)
            if np.abs(U_yeni - U).max() < self.tol:
                U = U_yeni; break
            U = U_yeni
        self.cluster_centers_, self.uyelik_ = C, U
        self.labels_ = U.argmax(1)
        return self

    def predict(self, X):
        return self._uyelik(np.asarray(X, float), self.cluster_centers_).argmax(1)


class DIANA(BaseEstimator, ClusterMixin):
    """DIvisive ANAlysis: tek dev kümeden başlayıp her adımda çapı en büyük kümeyi ikiye böler (Kaufman & Rousseeuw)."""

    def __init__(self, n_clusters=3):
        self.n_clusters = n_clusters

    def _bol(self, D, idx):
        alt = D[np.ix_(idx, idx)]; n = len(idx)
        kiymik = [int(np.argmax(alt.sum(1) / max(n - 1, 1)))]
        kalan = [i for i in range(n) if i != kiymik[0]]
        while len(kalan) > 1:
            k_arr, s_arr = np.array(kalan), np.array(kiymik)
            fark = alt[np.ix_(k_arr, k_arr)].sum(1) / (len(kalan) - 1) - alt[np.ix_(k_arr, s_arr)].mean(1)
            if fark.max() <= 0:
                break
            j = kalan[int(np.argmax(fark))]
            kiymik.append(j); kalan.remove(j)
        return idx[np.array(kalan)], idx[np.array(kiymik)]

    def fit(self, X, y=None):
        X = np.asarray(X, float); D = squareform(pdist(X)); kumeler = [np.arange(len(X))]
        while len(kumeler) < self.n_clusters:
            cap = [D[np.ix_(c, c)].max() if len(c) > 1 else -1 for c in kumeler]
            i = int(np.argmax(cap))
            if cap[i] <= 0:
                break
            kumeler += list(self._bol(D, kumeler.pop(i)))
        et = np.empty(len(X), int)
        for j, c in enumerate(kumeler):
            et[c] = j
        self.labels_ = et
        return self


class RastgeleTaban(BaseEstimator, ClusterMixin):
    """Hiçbir şey öğrenmeyen karşılaştırma tabanı: her ülkeye rastgele bir segment verir."""

    def __init__(self, n_clusters=3, random_state=None):
        self.n_clusters, self.random_state = n_clusters, random_state

    def fit(self, X, y=None):
        self.labels_ = np.random.default_rng(self.random_state).integers(0, self.n_clusters, len(X))
        return self


class MerkezAtayici(BaseEstimator, ClusterMixin):
    """predict() yöntemi olmayan bir kümeleyiciyi sarar: eğitimde bulunan segmentlerin merkezlerini saklar,
    yeni gelen ülkeyi en yakın merkeze atar. Gürültü (-1) etiketleri merkez hesabına girmez."""

    def __init__(self, model=None):
        self.model = model

    def fit(self, X, y=None):
        X = np.asarray(X, float)
        self.model_ = clone(self.model).fit(X)
        et = np.asarray(getattr(self.model_, "labels_", None) if hasattr(self.model_, "labels_") else self.model_.predict(X))
        self.siniflar_ = np.unique(et[et >= 0])
        self.cluster_centers_ = np.array([X[et == j].mean(0) for j in self.siniflar_])
        self.labels_ = et
        return self

    def predict(self, X):
        return self.siniflar_[cdist(np.asarray(X, float), self.cluster_centers_).argmin(1)]


# ── Kaydedilmiş modeli kullan ───────────────────────────────────────────────
def segment_ata(ham_kayit: pd.DataFrame, model_yolu: str | Path = MODEL_YOLU) -> pd.DataFrame:
    """Ham veri biçimindeki ülke kayıtlarına (veri_oku çıktısı) segment ve PCA koordinatları atar."""
    import joblib
    paket = joblib.load(model_yolu)
    X = gosterge_uret(ham_kayit)
    X.loc[X["Vergi geliri"] == 0, "Vergi geliri"] = np.nan        # karar defteriyle aynı satır bazlı düzeltme
    ham_seg = paket["boru_hatti"].predict(X)
    seg = np.array([paket["segment_esleme"][int(s)] for s in ham_seg])
    pc1 = paket["pca_boru"].transform(X)[:, 0] * paket["pc1_isaret"]
    cikti = pd.DataFrame({"Ülke": ham_kayit["Ülke"].values, "Segment no": seg,
                          "Segment": [paket["segment_adlari"][int(s)] for s in seg],
                          "PC1 (kalkınma ekseni)": pc1}, index=ham_kayit.index)
    cikti["Eksik gösterge"] = X.isna().sum(1).values
    cikti["Uyarı"] = np.where(cikti["Eksik gösterge"] > paket.get("eksik_esigi", 5),
                              "Veri yetersiz: karar için göstergeler tamamlanmalı", "")
    return cikti
