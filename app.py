import random
import time
import io
import pandas as pd
import streamlit as st
from gtts import gTTS
from pydub import AudioSegment

st.set_page_config(
    page_title="Türkçe Yalancı Sözcükler ve Sözcüksel Karar Görevi",
    layout="wide"
)

def turkce_kucult(metin):
    if not isinstance(metin, str):
        return metin
    return metin.replace('İ', 'i').replace('I', 'ı').lower()

def turkce_buyut(metin):
    if not isinstance(metin, str):
        return metin
    return metin.replace('i', 'İ').replace('ı', 'I').upper()

def bas_harf_buyut(metin):
    if not metin:
        return metin
    return turkce_buyut(metin[:1]) + turkce_kucult(metin[1:])

# --- 1. DİLBİLİMSEL KURALLAR VE SES ENVANTERİ ---
KALIN_ILK = ['a', 'ı', 'o', 'u']
KALIN_DIGER = ['a', 'ı', 'u']
INCE_ILK = ['e', 'i', 'ö', 'ü']
INCE_DIGER = ['e', 'i', 'ü']
TUM_UNLULER = ['a', 'ı', 'o', 'u', 'e', 'i', 'ö', 'ü']

BAS_UNSUZ = [
    'b', 'c', 'ç', 'd', 'f', 'g', 'h', 'k', 'l',
    'm', 'n', 'p', 'r', 's', 'ş', 't', 'v', 'y', 'z'
]
IC_UNSUZ = [
    'b', 'c', 'ç', 'd', 'f', 'g', 'ğ', 'h', 'k', 'l',
    'm', 'n', 'p', 'r', 's', 'ş', 't', 'v', 'y', 'z'
]
SON_UNSUZ = [
    'ç', 'f', 'ğ', 'h', 'k', 'l', 'm', 'n',
    'p', 'r', 's', 'ş', 't', 'v', 'y', 'z'
]
TUM_UNSUZLER = IC_UNSUZ + ['j']
SERT_UNSUZLER = ['p', 'ç', 't', 'k', 'f', 'h', 's', 'ş']
OTUMLU_ENGEL = ['b', 'c', 'd', 'g']

SON_OBEKLER = [
    "lk", "lp", "lt", "lç", "nk", "nt", "nç",
    "rk", "rp", "rt", "rç", "rs", "rş", "st", "şt", "kt", "ft"
]

GERCEK_SOZCUKLER = [
    "masa", "kalem", "defter", "çanta", "kapı", "güneş",
    "deniz", "kitap", "bardak", "yıldız", "orman", "kedi",
    "elma", "armut", "kiraz", "üzüm", "kavun", "ekmek",
    "yemek", "çiçek", "böcek", "köpek", "bebek", "çilek",
    "okul", "oyun", "burun", "balık", "kaşık", "bıçak",
    "uçak", "yatak", "yaprak", "toprak", "bayrak", "parmak"
]

EK_GERCEK_KONTROL = [
    "kasa", "yasa", "tasa", "paşa", "maşa", "kelam", "yapı",
    "sapı", "tapı", "beniz", "geniz", "hitap", "çardak", "harman",
    "yedi", "dedi", "beli", "deli", "veli", "seli", "teli",
    "alma", "börek", "çörek", "kürek", "yürek", "kepek", "göbek",
    "elek", "melek", "yelek", "felek", "dilek", "bilek", "okur",
    "koyun", "boyun", "fırın", "yarın", "karın", "kalın", "yalın",
    "salık", "alık", "açık", "beşik", "eşik", "ışık", "aşık",
    "sıcak", "kucak", "ocak", "bacak", "saçak", "kaçak", "batak",
    "çatak", "ortak", "mutfak", "ırmak", "tırnak", "durak", "kurak"
]

BILINEN_GERCEKLER = set(GERCEK_SOZCUKLER + EK_GERCEK_KONTROL)

# --- 2. İÇSEL YAPI VE SESDİZİMSEL OLASILIK HESAPLAYICILAR ---
def bigram_tablosu_olustur(sozlukce):
    sayac = {}
    toplam = 0
    for w in sozlukce:
        temiz = f"^{turkce_kucult(w)}$"
        for i in range(len(temiz) - 1):
            ikili = temiz[i:i + 2]
            sayac[ikili] = sayac.get(ikili, 0) + 1
            toplam += 1
    if toplam == 0:
        return {}
    return {k: v / toplam for k, v in sayac.items()}

BIGRAM_TABLOSU = bigram_tablosu_olustur(BILINEN_GERCEKLER)

def sesdizimsel_olasilik_bul(sozcuk):
    temiz = f"^{turkce_kucult(sozcuk)}$"
    if len(temiz) < 2 or not BIGRAM_TABLOSU:
        return 0.0
    skorlar = [
        BIGRAM_TABLOSU.get(temiz[i:i + 2], 0.0)
        for i in range(len(temiz) - 1)
    ]
    ort = sum(skorlar) / len(skorlar)
    return round(ort * 100, 3)

def seslem_sayisi_bul(sozcuk):
    kucuk = turkce_kucult(sozcuk)
    return sum(1 for h in kucuk if h in TUM_UNLULER)

def seslem_iskeleti_bul(sozcuk):
    kucuk = turkce_kucult(sozcuk)
    v_idx = [i for i, h in enumerate(kucuk) if h in TUM_UNLULER]
    if not v_idx:
        return ""
    sinirlar = [0]
    for k in range(1, len(v_idx)):
        if v_idx[k] - v_idx[k - 1] == 1:
            sinirlar.append(v_idx[k])
        else:
            sinirlar.append(v_idx[k] - 1)
    heceler = []
    for k in range(len(sinirlar)):
        bas = sinirlar[k]
        son = sinirlar[k + 1] if k + 1 < len(sinirlar) else len(kucuk)
        parca = kucuk[bas:son]
        iskelet = "".join(
            "Ünlü" if h in TUM_UNLULER else "Ünsüz" for h in parca
        )
        heceler.append(iskelet)
    return ".".join(heceler)

def seslem_agirligi_bul(iskelet):
    parcalar = iskelet.split(".")
    agir_var = any(p.endswith("Ünsüz") for p in parcalar if p)
    return "Ağır (Kapalı Seslem)" if agir_var else "Hafif (Açık Seslem)"

# --- 3. SESDİZİMSEL ÜRETİM MOTORU ---
def unlu_sec(unlu_tipi, ilk_mi):
    if unlu_tipi == "kalin":
        havuz = KALIN_ILK if ilk_mi else KALIN_DIGER
    else:
        havuz = INCE_ILK if ilk_mi else INCE_DIGER
    return random.choice(havuz)

def sonses_sec(son_mi):
    havuz = SON_UNSUZ if son_mi else IC_UNSUZ
    agirlik = [1 if u == 'ğ' else 5 for u in havuz]
    return random.choices(havuz, weights=agirlik)[0]

def onses_sec(ilk_mi, onceki_tip, onceki_son):
    havuz = list(BAS_UNSUZ if ilk_mi else IC_UNSUZ)
    if onceki_tip == "unsuz":
        havuz = [u for u in havuz if u != 'ğ']
        if onceki_son in OTUMLU_ENGEL:
            havuz = [u for u in havuz if u not in SERT_UNSUZLER]
        elif onceki_son in SERT_UNSUZLER:
            havuz = [u for u in havuz if u not in OTUMLU_ENGEL]
    return random.choice(havuz)

def hece_uret(
    unlu_tipi, onceki_tip, onceki_son,
    unsuz_say, ilk_mi, son_mi, ileri=False
):
    unlu = unlu_sec(unlu_tipi, ilk_mi)

    if onceki_tip == "unlu":
        if ileri:
            yapilar = ["CV", "CVC", "CVCC"]
            agirliklar = [50, 38, 12]
        else:
            yapilar = ["CV", "CVC"]
            agirliklar = [55, 45]
    elif unsuz_say >= 2:
        yapilar = ["VC", "V"]
        agirliklar = [70, 30]
    else:
        if ileri:
            yapilar = ["CV", "CVC", "VC", "V", "CVCC", "VCC"]
            agirliklar = [40, 35, 8, 5, 8, 4]
        else:
            yapilar = ["CV", "CVC", "VC", "V"]
            agirliklar = [45, 40, 10, 5]

    yapi = random.choices(yapilar, weights=agirliklar)[0]

    if yapi == "V":
        return unlu
    if yapi == "VC":
        return unlu + sonses_sec(son_mi)
    if yapi == "CV":
        return onses_sec(ilk_mi, onceki_tip, onceki_son) + unlu
    if yapi == "CVC":
        onses = onses_sec(ilk_mi, onceki_tip, onceki_son)
        return onses + unlu + sonses_sec(son_mi)
    if yapi == "VCC":
        return unlu + random.choice(SON_OBEKLER)
    if yapi == "CVCC":
        onses = onses_sec(ilk_mi, onceki_tip, onceki_son)
        return onses + unlu + random.choice(SON_OBEKLER)
    return unlu

def kuralli_sozcuk_uret(alt_sinir, ust_sinir, ileri=False):
    alt = min(alt_sinir, ust_sinir)
    ust = max(alt_sinir, ust_sinir)
    ses_sayisi = random.randint(alt, ust)
    unlu_tipi = random.choice(["kalin", "ince"])
    sozcuk = ""
    onceki_tip = ""
    onceki_son = ""
    unsuz_say = 0

    for i in range(ses_sayisi):
        ilk_mi = (i == 0)
        son_mi = (i == ses_sayisi - 1)
        hece = hece_uret(
            unlu_tipi, onceki_tip, onceki_son,
            unsuz_say, ilk_mi, son_mi, ileri
        )
        sozcuk += hece
        onceki_son = sozcuk[-1]

        if onceki_son
