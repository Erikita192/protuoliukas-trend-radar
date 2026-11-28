"""Protuoliuko galimybiu centras V25: vieno failo atnaujinimas.

Pakeiskite esamos GitHub saugyklos upgrade_v24.py situo failu.
Esamas .github/workflows/apply-v24.yml automatiskai paleis ji po commit.
Modulis yra ir V25 UI/planavimo logika, todel kitu failu kelti nereikia.
Neistrina jokiu V24 duomenu ir nenusprendzia, ka realiai mokytojas mokesi.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import io
import re
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
APP = ROOT / "streamlit_app.py"
DATA_FILE = ROOT / "data" / "ugdymo_temų_planai_v25.csv"
VERSION_DATE = date(2026, 11, 28)
SCHOOL_YEAR = "2026-2027"
MINISTRY_URL = "https://smsm.lrv.lt/lt/veiklos-sritys-1/smm-svietimas/20252026-m-m-ir-20262027-m-m-mokiniu-atostogos/"
OFFICIAL_DIRECTORY = "https://emokykla.lt/bendrosios-programos/visos-bendrosios-programos"

EARLY_AREAS = [
    "Visos ugdymosi sritys", "Mūsų sveikata ir gerovė", "Aš ir bendruomenė",
    "Aš kalbų pasaulyje", "Tyrinėju ir pažįstu aplinką", "Kuriu ir išreiškiu",
]
PRE_AREAS = [
    "Visos ugdymo sritys", "Kalbinis ugdymas", "Matematinis ugdymas",
    "Gamtamokslinis ugdymas", "Visuomeninis ugdymas", "Meninis ugdymas",
    "Sveikatos ir fizinis ugdymas",
]
COMMON = ["Lietuvių kalba ir literatūra", "Matematika", "Muzika", "Dailė", "Technologijos",
          "Fizinis ugdymas", "Etika", "Tikyba"]


def subjects_for_grade(grade: int) -> list[str]:
    """Leistini filtru pasirinkimai; nepriskiria pamoku kiekvienai Lietuvos mokyklai."""
    if grade <= 4:
        rows = COMMON + ["Gamtos mokslai", "Visuomeninis ugdymas", "Informatika (integruota)"]
        if grade >= 2:
            rows += ["Anglų kalba"]
    elif grade <= 6:
        rows = COMMON + ["Anglų kalba", "Istorija", "Gamtos mokslai", "Informatika", "Gyvenimo įgūdžiai"]
        if grade == 6:
            rows += ["Geografija"]
    elif grade <= 8:
        rows = COMMON + ["Anglų kalba", "Istorija", "Geografija", "Biologija", "Fizika", "Informatika", "Gyvenimo įgūdžiai"]
        if grade == 8:
            rows += ["Chemija"]
    else:
        rows = COMMON + ["Anglų kalba", "Istorija", "Geografija", "Biologija", "Chemija", "Fizika",
                         "Informatika", "Gyvenimo įgūdžiai", "Ekonomika ir verslumas", "Pilietiškumo pagrindai"]
        if grade >= 11:
            rows += ["Filosofija", "Psichologija"]
    return ["Visi dalykai"] + sorted(set(rows), key=str.casefold)


PROGRAM_URLS = {
    "Ikimokyklinis ugdymas": "https://emokykla.lt/bendrosios-programos/visos-bendrosios-programos/57",
    "Priešmokyklinis ugdymas": "https://emokykla.lt/bendrosios-programos/visos-bendrosios-programos/8",
    "Matematika": "https://emokykla.lt/bendrosios-programos/visos-bendrosios-programos/5",
    "Geografija": "https://emokykla.lt/bendrosios-programos/visos-bendrosios-programos/31",
    "Muzika": "https://emokykla.lt/bendrosios-programos/visos-bendrosios-programos/41",
}
UPDATES = {
    "Matematika": "https://emokykla.lt/metodine-medziaga/medziaga/perziura/553",
    "Muzika": "https://emokykla.lt/metodine-medziaga/medziaga/perziura/125",
}

# Redakciniai orientyrai, NE konkretaus pusmecio planai.
# Ju tikslas - leisti naudotis ideju funkcija, net kai tikslios savaites nezinomos.
EDITORIAL = {
    "Muzika": ["Ritminiai dariniai ir garsų trukmė", "Muzikos klausymasis ir kūrinio nuotaika", "Muzikiniai instrumentai ir tembrai", "Melodijos kryptis ir kartojimas"],
    "Geografija": ["Geografinis žemėlapis ir sutartiniai ženklai", "Žemės sandara ir gamtos procesai", "Geografinės koordinatės ir orientavimasis", "Klimato ir orų stebėjimas"],
    "Matematika": ["Skaičiai ir jų vaizdavimas", "Trupmenų pažinimas ir lyginimas", "Geometrinės figūros ir kampai", "Matematinės problemos ir duomenys"],
    "Lietuvių kalba ir literatūra": ["Teksto supratimas", "Žodžių reikšmės ir vartojimas", "Rašybos ir skyrybos tyrinėjimas", "Kūrybinis pasakojimas"],
    "Gamtos mokslai": ["Gyvoji ir negyvoji gamta", "Tyrinėjimai ir stebėjimai", "Medžiagų savybės", "Gamtos reiškiniai"],
    "Istorija": ["Istorinių šaltinių tyrinėjimas", "Chronologija ir laiko juostos", "Istorijos įvykių priežastys ir pasekmės"],
    "Informatika": ["Veiksmų seka ir algoritmai", "Duomenų rūšiavimas ir vaizdavimas", "Skaitmeninis saugumas"],
}
EARLY_EDITORIAL = {
    "Mūsų sveikata ir gerovė": ["Judėjimas ir kūno galimybės", "Kasdienė higiena ir savarankiškumas", "Saugus elgesys"],
    "Aš ir bendruomenė": ["Bendradarbiavimas ir draugystė", "Emocijų atpažinimas", "Mano pasirinkimai ir ribos"],
    "Aš kalbų pasaulyje": ["Klausymasis ir pasakojimas", "Vaizdų ir ženklų supratimas", "Žodyno plėtojimas"],
    "Tyrinėju ir pažįstu aplinką": ["Daiktų rūšiavimas ir lyginimas", "Metų laikų kaita", "Gyvūnų ir augalų tyrinėjimas"],
    "Kuriu ir išreiškiu": ["Ritmų kūrimas", "Spalvų ir formų bandymai", "Vaizduotės žaidimai"],
}
PRE_EDITORIAL = {
    "Kalbinis ugdymas": ["Pasakojimo kūrimas", "Garsų ir skiemenų tyrinėjimas"],
    "Matematinis ugdymas": ["Kiekiai ir skaičiai", "Erdvė ir figūros"],
    "Gamtamokslinis ugdymas": ["Stebėjimas ir bandymai", "Gyvosios gamtos pažinimas"],
    "Visuomeninis ugdymas": ["Bendruomenė ir susitarimai", "Laikas ir tradicijos"],
    "Meninis ugdymas": ["Muzikos ir vaizdo raiška", "Kūrybiniai eksperimentai"],
    "Sveikatos ir fizinis ugdymas": ["Saugumas ir sveikata", "Koordinacija ir judėjimas"],
}


# Saltinis: SMSM 2026–2027 m. m. atostogu lentele (ne konkretus mokyklos planas).
def holiday_ranges(grade: int, year: str) -> list[tuple[date, date, str]]:
    if year != SCHOOL_YEAR:
        return []
    base = [
        ("2026-11-02", "2026-11-08", "Rudens atostogos"),
        ("2026-12-21", "2027-01-03", "Kalėdų atostogos"),
        ("2027-02-15", "2027-02-21", "Žiemos atostogos"),
        ("2027-03-29" if grade >= 11 else "2027-03-22",
         "2027-04-04" if grade >= 11 else "2027-03-29", "Pavasario atostogos"),
    ]
    return [(date.fromisoformat(a), date.fromisoformat(b), name) for a, b, name in base]


def public_holidays(year: int) -> set[date]:
    """Svarbesnes mokykloje nedarbo dienos; mokyklos kalendorius gali skirtis."""
    return {date(year, 1, 1), date(year, 2, 16), date(year, 3, 11),
            date(year, 5, 1), date(year, 6, 24), date(year, 7, 6),
            date(year, 8, 15), date(year, 11, 1), date(year, 11, 2),
            date(year, 12, 24), date(year, 12, 25), date(year, 12, 26)}


def school_weeks(year: str, grade: int, start_override: date | None = None,
                 end_override: date | None = None) -> list[dict]:
    """Suskaiciuoja realias kalendorines savaites su bent 1 darbo diena.

    Nesulygina savaites su visoms mokykloms vienodu pamoku sk. Atostogos ir
    fiksuotos sventines dienos praleidziamos. 11–12 kl. Velykos skiriasi.
    """
    first_year = int(year.split("-")[0])
    start = start_override or date(first_year, 9, 1)
    end = end_override or date(first_year + 1, 6, 30)
    if end < start:
        return []
    breaks = holiday_ranges(grade, year)
    non_work = public_holidays(first_year) | public_holidays(first_year + 1)
    monday = start - timedelta(days=start.weekday())
    weeks = []
    while monday <= end:
        fr, to = max(start, monday), min(end, monday + timedelta(days=6))
        active = [d for i in range((to - fr).days + 1) if (
            (d := fr + timedelta(days=i)).weekday() < 5 and d not in non_work and
            not any(a <= d <= b for a, b, _ in breaks)
        )]
        if active:
            weeks.append({"number": len(weeks) + 1, "start": active[0], "end": active[-1], "monday": monday,
                          "days": len(active)})
        monday += timedelta(days=7)
    return weeks


REQUIRED = ("mokslo_metai", "pakopa", "klase", "dalykas", "amzius", "tema",
            "savaiciu_sk", "temos_eile", "saltinis", "nuoroda", "patikrinta")
CSV_TEMPLATE = ",".join(REQUIRED) + "\n"


def parse_plan(csv_bytes: bytes | str) -> list[dict]:
    """Importuoja faktinio ilgalaikio plano duomenis; jokiu 'mokyta' rankiniu zyminiu."""
    raw = csv_bytes.decode("utf-8-sig") if isinstance(csv_bytes, bytes) else csv_bytes.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(raw))
    if reader.fieldnames is None or not set(REQUIRED).issubset(reader.fieldnames):
        raise ValueError("Plane trūksta stulpelių: " + ", ".join(k for k in REQUIRED if k not in (reader.fieldnames or [])))
    out = []
    for i, row in enumerate(reader, 2):
        if not (row.get("tema") or "").strip():
            continue
        try:
            weeks, order = int(row["savaiciu_sk"]), int(row["temos_eile"])
        except (ValueError, TypeError):
            raise ValueError(f"{i} eilutė: savaiciu_sk ir temos_eile privalo būti skaičiai")
        if not 1 <= weeks <= 30 or not 1 <= order <= 999:
            raise ValueError(f"{i} eilutė: netinkama temos trukmė arba eilės numeris")
        uri = (row.get("nuoroda") or "").strip()
        if uri:
            p = urlparse(uri)
            if p.scheme != "https" or not p.netloc:
                raise ValueError(f"{i} eilutė: šaltinio nuoroda turi būti https://")
        out.append({k: (row.get(k) or "").strip() for k in REQUIRED} |
                   {"weeks": weeks, "order": order})
    if len(out) > 2000:
        raise ValueError("Viršytas 2000 temų limitas")
    return out


def plan_for(rows: list[dict], year: str, level: str, grade: str, subject: str, age: str) -> list[dict]:
    chosen = [r for r in rows if r["mokslo_metai"] == year and r["pakopa"] == level and
              r["klase"] == grade and r["dalykas"] == subject and r["amzius"] == age]
    return sorted(chosen, key=lambda r: (r["order"], r["tema"].casefold()))


def schedule(rows: list[dict], reference: date, year: str, grade: int,
             start_override: date | None = None, end_override: date | None = None) -> list[dict]:
    weeks = school_weeks(year, grade, start_override, end_override)
    if not weeks:
        return []
    output = []
    pos = 0
    for row in rows:
        part = weeks[pos:pos + row["weeks"]]
        if not part:
            output.append({**row, "status": "Už mokslo metų ribų", "start": None, "end": None})
            continue
        a, b = part[0]["start"], part[-1]["end"]
        status = "Pagal planą jau nagrinėta" if b < reference else ("Aktualu dabar" if a <= reference <= b else "Artėja")
        output.append({**row, "status": status, "start": a, "end": b, "counted_weeks": len(part)})
        pos += row["weeks"]
    return output


def ideas_for(topic: str, subject: str, age: str = "") -> list[str]:
    """3 redakciniai skirtingos veiksmu mechanikos pavyzdziai."""
    if "muzik" in subject.casefold():
        return [
            f"Ritmo detektyvas: mokinys išgirsta 3 trumpas ritmines sekas ir parenka, kuri atitinka temą „{topic}“; atsakymą paaiškina.",
            f"Surask pasikeitimą: klausosi dviejų trumpų garsinių pavyzdžių ir pastebi tempo, trukmės arba tembro skirtumą, susietą su tema „{topic}“.",
            f"Sukurk savo variantą: iš 4 garso ar ritmo elementų sudėlioja naują seką ir argumentuoja pasirinkimą pagal „{topic}“.",
        ]
    if "geograf" in subject.casefold():
        return [
            f"Žemėlapio tyrimas: susieja 5 sutartinius ženklus arba vietas su duomenimis, reikalingais temai „{topic}“.",
            f"Klaidos paieška: pateikiami 3 teiginiai apie „{topic}“; mokinys randa klaidingą ir pataiso remdamasis žemėlapiu arba schema.",
            f"Priežasties–pasekmės grandinė: sudėlioja 4 korteles, aiškinančias geografinį reiškinį „{topic}“.",
        ]
    if "matematik" in subject.casefold():
        return [
            f"Sukonstruok modelį: vaikas konkrečiais objektais ar figūromis atvaizduoja 3 skirtingus „{topic}“ atvejus.",
            f"Klaidos detektyvas: trijuose sprendimuose randa neteisingą žingsnį ir paaiškina taisymą (tema „{topic}“).",
            f"Kintančių sąlygų uždavinys: palygina du panašius uždavinius, kuriuose pakeistas vienas dydis, ir nustato poveikį atsakymui.",
        ]
    if age:
        return [
            f"Surask porą: vaikas pagal dvi ryškias iliustracijas atrenka temą „{topic}“ atitinkantį objektą; netinkamas švelniai grįžta.",
            f"Kas pasikeitė? Parodoma ta pati situacija prieš ir po vieno aiškaus pokyčio; vaikas jį nurodo arba parodo.",
            f"Sutvarkyk seką: 3 iliustruotus veiksmus sudėlioja tinkama tvarka; suaugusysis įvardija, kas įvyko.",
        ]
    return [
        f"Palygink du pavyzdžius: mokinys išvardija po 2 jų panašumus ir skirtumus, susijusius su „{topic}“.",
        f"Ištaisyk klaidą: iš 3 teiginių atrenka netikslų, paaiškina ir pateikia taisyklingą variantą.",
        f"Pritaikyk žinias: pagal naują realaus gyvenimo situaciją pasiūlo sprendimą ir pagrindžia jį „{topic}“ sąvokomis.",
    ]


def prompt_for(level: str, grade: str, subject: str, age: str, topic: str, examples: list[str],
               source_url: str, time_status: str) -> str:
    who = age if level == "Ikimokyklinis ugdymas" else grade or level
    return (f"Sukurk originalų, Lietuvoje ugdymui tinkamą pilną priemonių rinkinį.\n"
            f"Pakopa: {level}; klasė/grupė: {who}; dalykas/sritis: {subject}.\n"
            f"Tema: {topic}. Laiko patikimumas: {time_status}.\n"
            f"Oficialios programos šaltinis: {source_url}.\n"
            f"SVARBU: patikrink aktualią oficialios programos redakciją, neišgalvok konkrečios mokymo savaitės.\n"
            f"Pateik išbaigtą 24–40 užduočių rinkinį, suskirstytą į 3 sudėtingumo lygius, su teisingais atsakymais, klaidų taisymu, variacijomis.\n"
            f"Pateiktų mechanikų pavyzdžiai (išplėtok savitai):\n" +
            "\n".join(f"{i}. {ex}" for i, ex in enumerate(examples, 1)) +
            "\nNekopijuok kitų autorių iliustracijų ar tekstų; pasiūlyk originalią vizualinę kryptį ir aiškius kūrimo žingsnius PDF, PPT arba HTML formatui.")


def _source_choice(level: str, subject: str) -> str:
    if level != "Mokyklinis ugdymas":
        return PROGRAM_URLS[level]
    return PROGRAM_URLS.get(subject, OFFICIAL_DIRECTORY)


def _try_live_source(url: str) -> dict:
    """Tik iš anksto patvirtintu official domain; be mokamo API."""
    from urllib.request import Request, urlopen
    if urlparse(url).hostname != "emokykla.lt" or not url.startswith("https://"):
        raise ValueError("Tikrinami tik oficialūs Emokyklos šaltiniai")
    req = Request(url, headers={"User-Agent": "Protuoliukas-V25-SourceMonitor/1.0"})
    with urlopen(req, timeout=9) as response:
        if response.status != 200:
            raise OSError(f"HTTP {response.status}")
        last_mod = response.headers.get("Last-Modified", "")
        etag = response.headers.get("ETag", "")
        body = response.read(500000)
    if len(body) < 1000:
        raise OSError("Nepakankamas atsakymas")
    changed_after_review = False
    if last_mod:
        try:
            changed_after_review = parsedate_to_datetime(last_mod).date() > VERSION_DATE
        except (ValueError, TypeError, OverflowError):
            pass
    return {"date": date.today().isoformat(), "etag": etag, "last_modified": last_mod,
            "hash": hashlib.sha256(body).hexdigest()[:16], "updated": changed_after_review}



GRADE_EDITORIAL = {'Matematika': {1: ['Skaičiai iki 20', 'Sudėtis ir atimtis', 'Figūrų atpažinimas'], 2: ['Dviženkliai skaičiai', 'Daugybos prasmė', 'Laikas ir pinigai'], 3: ['Daugyba ir dalyba', 'Trupmena kaip dalis', 'Perimetras'], 4: ['Veiksmai su didesniais skaičiais', 'Trupmenos', 'Plotas ir duomenys'], 5: ['Natūralieji skaičiai', 'Paprastosios trupmenos', 'Kampų matavimas'], 6: ['Procentų pradmenys', 'Santykiai ir proporcijos', 'Geometrinių figūrų plotai'], 7: ['Neigiamieji skaičiai', 'Algebrinės išraiškos', 'Lygtys'], 8: ['Tiesinės funkcijos', 'Lygčių sistemos', 'Statistika'], 9: ['Kvadratinės funkcijos', 'Nelygybės', 'Panašūs trikampiai'], 10: ['Trigonometrija', 'Funkcijų grafikai', 'Erdvinė geometrija'], 11: ['Sekos', 'Trigonometrinės funkcijos', 'Išvestinės įvadas'], 12: ['Išvestinės taikymas', 'Integralų pradmenys', 'Egzamino uždavinių strategijos']}, 'Muzika': {1: ['Garsų aukštis', 'Ritmo atkartojimas', 'Muzika ir judesys'], 2: ['Ritmo piešiniai', 'Dainos frazės', 'Instrumentų garsai'], 3: ['Metriniai akcentai', 'Melodijos kryptis', 'Muzikos nuotaika'], 4: ['Natų ir pauzių trukmės', 'Instrumentų šeimos', 'Muzikinė forma'], 5: ['Ritmas ir metras', 'Melodijos motyvai', 'Liaudies muzikos bruožai'], 6: ['Muzikos formos', 'Instrumentų tembrai', 'Muzikos žanrai'], 7: ['Muzikos stiliai ir epochos', 'Daugiabalsiškumas', 'Muzika ir kultūra'], 8: ['Muzikos technologijos', 'Populiariosios muzikos žanrai', 'Muzikos analizė'], 9: ['Muzikos istorija', 'Kūrinio struktūra', 'Muzika ir visuomenė'], 10: ['Interpretacijų palyginimas', 'Šiuolaikinė muzika', 'Muzikinis projektas'], 11: ['Muzikos kalbos analizė', 'Epochų kūriniai', 'Muzikos kūryba'], 12: ['Muzikos interpretacija', 'Autorinis projektas', 'Muzikos kontekstai']}, 'Geografija': {6: ['Žemėlapio ženklai', 'Mastelis ir atstumai', 'Žemynai ir vandenynai'], 7: ['Europos geografija', 'Klimato juostos', 'Gyventojų pasiskirstymas'], 8: ['Pasaulio regionai', 'Migracija', 'Ūkinė veikla'], 9: ['Lietuvos geografinė padėtis', 'Lietuvos gamtiniai regionai', 'Lietuvos ūkis'], 10: ['Globalizacija', 'Klimato kaita', 'Urbanizacija'], 11: ['Geografiniai tyrimai', 'Geopolitiniai regionai', 'Ekonominiai ryšiai'], 12: ['Regionų analizė', 'Aplinkosauga', 'Geografinės informacijos interpretavimas']}, 'Lietuvių kalba ir literatūra': {1: ['Garsai ir raidės', 'Skiemenų sudarymas', 'Trumpų sakinių skaitymas'], 2: ['Sakinių sudarymas', 'Teksto įvykių seka', 'Žodžių rašyba'], 3: ['Teksto veikėjai', 'Kalbos dalių pradmenys', 'Pasakojimo planas'], 4: ['Pagrindinė mintis', 'Tiesioginė kalba', 'Pasakojimo kūrimas'], 5: ['Teksto tema', 'Daiktavardžio formos', 'Pasakojimo struktūra'], 6: ['Veiksmažodžio vartojimas', 'Teksto argumentai', 'Veikėjo analizė'], 7: ['Sakinio sandara', 'Teksto stilius', 'Pasakojimo analizė'], 8: ['Argumentuotas rašymas', 'Sakinio dalių ryšiai', 'Literatūros žanrai'], 9: ['Samprotavimo struktūra', 'Literatūrinė interpretacija', 'Raiškos priemonės'], 10: ['Literatūros kontekstai', 'Argumentavimo strategijos', 'Tekstų lyginimas'], 11: ['Literatūros epochos', 'Analitinis rašinys', 'Autoriaus pozicija'], 12: ['Kūrinio interpretacija', 'Probleminis rašinys', 'Teksto analizė']}}

def _example_topics(level: str, subject: str, grade: int = 0, age: str = "") -> list[str]:
    if level == "Ikimokyklinis ugdymas":
        if subject.startswith("Visos"):
            return [f"{t} ({age})" for a in EARLY_AREAS[1:] for t in EARLY_EDITORIAL[a][:1]]
        return [f"{t} ({age})" for t in EARLY_EDITORIAL.get(subject, [])]
    if level == "Priešmokyklinis ugdymas":
        if subject.startswith("Visos"):
            return [t for a in PRE_AREAS[1:] for t in PRE_EDITORIAL[a][:1]]
        return PRE_EDITORIAL.get(subject, [])
    if subject == "Visi dalykai":
        return ["Pasirinkite konkretų dalyką, kad idėjos būtų tikslingesnės"]
    if grade in GRADE_EDITORIAL.get(subject, {}):
        return GRADE_EDITORIAL[subject][grade]
    base = EDITORIAL.get(subject)
    if base:
        return [f"{t} – {grade} klasės lygmuo" for t in base]
    return [f"{subject}: tyrinėjimo užduotys ({grade} klasė)",
            f"{subject}: sąvokų taikymas ({grade} klasė)",
            f"{subject}: klaidų paieška ({grade} klasė)"]


def _read_data_file() -> list[dict]:
    if not DATA_FILE.is_file():
        return []
    try:
        return parse_plan(DATA_FILE.read_bytes())
    except (ValueError, OSError, UnicodeDecodeError):
        return []


def render_navigator(st, today: date, catalog_products=None):
    """V25 navigatorius: pagrindiniame ekrane tik pasirinkimas, temos ir kūrimo veiksmai."""
    st.markdown("### 🧭 Ugdymo temų navigatorius")

    choices = ["Ikimokyklinis ugdymas", "Priešmokyklinis ugdymas"] + [f"{n} klasė" for n in range(1, 13)]
    c1, c2, c3 = st.columns([1.1, 1, 1.4], gap="small")
    choice = c1.selectbox("Klasė / pakopa", choices, index=0, key="v25_level")
    level = choice if choice in choices[:2] else "Mokyklinis ugdymas"
    grade_num = int(choice.split()[0]) if level == "Mokyklinis ugdymas" else 0
    grade = str(grade_num) if grade_num else ""
    age = ""
    if level == "Ikimokyklinis ugdymas":
        age = c2.selectbox("Amžius", ["2–3 m.", "3–4 m.", "4–5 m."], key="v25_age")
        subject = c3.selectbox("Ugdymosi sritis", EARLY_AREAS, key="v25_early_area")
    elif level == "Priešmokyklinis ugdymas":
        c2.empty()
        subject = c3.selectbox("Ugdymo sritis", PRE_AREAS, key="v25_pre_area")
    else:
        c2.empty()
        subject = c3.selectbox("Dalykas", subjects_for_grade(grade_num), key="v25_subject")

    source_url = _source_choice(level, subject)
    plan_rows = _read_data_file()
    if "v25_imported_plan" in st.session_state:
        plan_rows = plan_rows + st.session_state["v25_imported_plan"]

    matched = []
    if subject not in ("Visi dalykai", "Visos ugdymosi sritys", "Visos ugdymo sritys"):
        matched = plan_for(plan_rows, SCHOOL_YEAR, level, grade, subject, age)
    result = schedule(matched, today, SCHOOL_YEAR, grade_num) if matched and grade_num else []
    past = [r for r in result if r["status"] == "Pagal planą jau nagrinėta"]
    now = [r for r in result if r["status"] == "Aktualu dabar"]
    future = [r for r in result if r["status"] == "Artėja"]

    if result:
        st.caption(f"{SCHOOL_YEAR} m. m. · {today:%Y-%m-%d} · temos pagal įkeltą planą")
        m1, m2, m3 = st.columns(3)
        m1.metric("Dabar", len(now))
        m2.metric("Artėja", len(future))
        m3.metric("Jau nagrinėta", len(past))
        tab_now, tab_next, tab_past = st.tabs(["📍 Dabar", "🗓️ Artėja", "✓ Jau nagrinėta"])
        with tab_now:
            if not now:
                st.info("Pagal planą šiuo metu aktyvių temų nėra.")
            for r in now:
                _render_idea(st, r["tema"], subject, level, grade, age, r["status"], source_url,
                             f"v25_now_{r['order']}", catalog_products)
        with tab_next:
            if not future:
                st.caption("Artėjančių temų plane nėra.")
            for r in future:
                _render_idea(st, r["tema"], subject, level, grade, age, r["status"], source_url,
                             f"v25_next_{r['order']}", catalog_products)
        with tab_past:
            st.caption("Šios temos pagal planą jau nagrinėtos; naujų priemonių prioritetuose jų neberodome.")
            for r in past:
                st.markdown(f"✓ **{r['tema']}** · {r['start']:%m-%d}–{r['end']:%m-%d}")
            if not past:
                st.caption("Kol kas praėjusių temų nėra.")
    else:
        st.caption("Idėjos pagal pasirinktą dalyką ar sritį · dėstymo laikas dar nepatvirtintas")
        topics = _example_topics(level, subject, grade_num, age)
        visible = [t for t in topics if "(patikrinti oficialų" not in t and
                   not t.startswith("Pasirinkite konkretų")]
        if visible:
            st.markdown("**Ką galima sukurti?**")
            for i, topic in enumerate(visible[:6], 1):
                _render_idea(st, topic, subject, level, grade, age,
                             "Idėja be patvirtintos dėstymo savaitės", source_url,
                             f"v25_general_{grade or age}_{subject}_{i}", catalog_products)
        else:
            st.info("Pasirinkite konkretų dalyką arba ugdymo sritį, kad matytumėte priemonių idėjas.")
        if not matched and level == "Mokyklinis ugdymas" and subject != "Visi dalykai":
            st.caption("Šiam dalykui dar nėra patikrinto savaitinio plano, todėl jau nagrinėtų temų nespėjame.")

    with st.expander("⚙️ Planai, šaltiniai ir nustatymai", expanded=False):
        st.markdown(f"**Ugdymo programa:** [Atidaryti oficialų šaltinį]({source_url})")
        if subject in UPDATES:
            st.markdown(f"**Papildoma medžiaga / pakeitimai:** [Peržiūrėti]({UPDATES[subject]})")
        st.caption("Bendrosios programos nebūtinai nurodo vienodą temų seką visoms mokykloms. "
                   "„Jau nagrinėta“ reiškia tik pagal patikrintą planą apskaičiuotą būseną.")
        if level != "Ikimokyklinis ugdymas":
            st.caption(f"Mokslo metai: {SCHOOL_YEAR} · atostogų šaltinis: [ŠMSM]({MINISTRY_URL}). "
                       "11–12 klasių pavasario atostogos skaičiuojamos atskirai.")
        else:
            st.caption("Darželiams mokinių atostogų kalendorius automatiškai netaikomas.")
        if st.button("🔎 Patikrinti oficialaus puslapio pakeitimus", key="v25_check_source"):
            try:
                state = _try_live_source(source_url)
                if state["updated"]:
                    st.warning("Puslapis keistas po modulio peržiūros datos. Patikrinkite pakeitimus.")
                else:
                    st.success("Puslapis pasiekiamas. Tai nėra teisinis programos redakcijos patvirtinimas.")
                st.caption(f"Tikrinta: {state['date']} · Last-Modified: {state['last_modified'] or 'nenurodyta'} "
                           f"· ETag: {state['etag'] or 'nenurodyta'} · kontrolinė suma: {state['hash']}")
            except Exception as ex:
                st.warning(f"Nepavyko patikrinti automatiškai ({type(ex).__name__}). Atidarykite šaltinį.")
        st.divider()
        st.markdown("**Ilgalaikio plano įkėlimas**")
        st.caption("Jei turite patikrintą temų planą su trukme savaitėmis, įkelkite jį vieną kartą. "
                   "Programa pati suskaičiuos praėjusias ir būsimas temas.")
        st.download_button("⬇️ CSV šablonas", CSV_TEMPLATE.encode("utf-8-sig"),
                           "ugdymo_temu_plano_sablonas_v25.csv", "text/csv", key="v25_csv_template")
        incoming = st.file_uploader("Įkelti planą (CSV)", type=["csv"], key="v25_plan_upload")
        if incoming is not None and st.button("Naudoti įkeltą planą", key="v25_plan_load"):
            try:
                st.session_state["v25_imported_plan"] = parse_plan(incoming.getvalue())
                st.rerun()
            except (ValueError, UnicodeDecodeError) as exc:
                st.error(str(exc))
        if "v25_imported_plan" in st.session_state:
            st.download_button("⬇️ Plano atsarginė kopija",
                               _to_csv(st.session_state["v25_imported_plan"]),
                               "ugdymo_planas_atsargine_kopija.csv", "text/csv", key="v25_save_plan")
            st.caption("Įkeltas planas laikomas tik šioje sesijoje. Nuolatiniam saugojimui "
                       "CSV įkelkite į GitHub `data/ugdymo_temų_planai_v25.csv`.")

def _to_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=REQUIRED, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue().encode("utf-8-sig")


def _render_idea(st, topic: str, subject: str, level: str, grade: str, age: str,
                 status: str, source_url: str, key_seed: str, catalog_products=None):
    with st.expander(f"💡 {topic}", expanded=False):
        examples = ideas_for(topic, subject, age if level == "Ikimokyklinis ugdymas" else "")
        st.markdown("**3 užduočių pavyzdžiai**")
        for i, ex in enumerate(examples, 1):
            st.write(f"{i}. {ex}")
        prompt = prompt_for(level, grade, subject, age, topic, examples, source_url, status)
        st.download_button("⬇️ ChatGPT užklausa visam rinkiniui", prompt.encode("utf-8"),
                           file_name=f"protuoliukas_v25_uzklausa_{key_seed}.txt",
                           mime="text/plain", key=f"{key_seed}_prompt")
        with st.expander("Daugiau informacijos", expanded=False):
            st.caption(status)
            if catalog_products:
                words = {t for t in re.findall(r"[\\wąčęėįšųūž]{4,}", topic.casefold()) if len(t) >= 6}
                matches = [p for p in catalog_products
                           if any(w in str(p.get("title", "")).casefold() for w in words)]
                st.caption(f"Pagal temos žodžius rasta panašių katalogo pavadinimų: {len(matches)}. "
                           "Tai nėra turinio sutapimo ar paklausos įrodymas.")
            st.code(prompt, language="text")


# Legacy V24 upgrade API retained unchanged because GitHub Actions still runs
# tests/test_v24_ideas.py and imports upgrade_text from this module.
IMPORT_OLD = "from radar import transformer as tr\n"
IMPORT_NEW = IMPORT_OLD + "from radar import idea_details_v24 as id24\n"
ACTION_OLD = """    for a in actions[:max_items]:
        render(st, action_html(a))
"""
ACTION_NEW = """    for a in actions[:max_items]:
        render(st, action_html(a))
        if a.kind == "kurti":
            found = id24.match_action(a, ALL_TOPICS)
            if found is not None:
                with st.expander("🔎 Konkrečios užduotys ir ChatGPT rinkinys", expanded=False):
                    idea_topic, selected_idea = found
                    safe_id = __import__("hashlib").sha1((idea_topic.id + ":" + selected_idea.title).encode("utf-8")).hexdigest()[:12]
                    id24.render_idea(st, idea_topic, selected_idea, ANALYSED, TODAY, key="v24_action_" + safe_id)
"""
LIB_OLD = '    st.markdown(f"**Rasta {len(picked_topics)} temų ir {n_ideas} konkrečių idėjų.**")\n'
LIB_NEW = LIB_OLD + '    id24.library_picker(st, picked_topics, ANALYSED, TODAY)\n'


def upgrade_text(source: str) -> str:
    """Original V23→V24 converter retained for the repository's regression tests."""
    if "from radar import idea_details_v24 as id24" in source:
        if all(s in source for s in ("id24.render_idea", "id24.library_picker", "GALIMYBIŲ CENTRAS · V24")):
            return source
        raise RuntimeError("Rasti daliniai V24 pakeitimai – nenorime jų dubliuoti.")
    if "GALIMYBIŲ CENTRAS · V23" not in source:
        raise RuntimeError("Neaptiktas V23 antraštės žymuo. Versija nepakeista.")
    changes = [(IMPORT_OLD, IMPORT_NEW), (ACTION_OLD, ACTION_NEW), (LIB_OLD, LIB_NEW)]
    result = source
    for old, new in changes:
        if result.count(old) != 1:
            raise RuntimeError("Reikalingas V23 kodo fragmentas nerastas vieną kartą: " + old[:60])
        result = result.replace(old, new, 1)
    result = result.replace("GALIMYBIŲ CENTRAS · V23", "GALIMYBIŲ CENTRAS · V24")
    result = result.replace('page_title="Protuoliuko galimybių centras · V23"',
                            'page_title="Protuoliuko galimybių centras · V24"')
    result = result.replace('"""PROTUOLIUKO GALIMYBIŲ CENTRAS V23',
                            '"""PROTUOLIUKO GALIMYBIŲ CENTRAS V24')
    ast.parse(result, filename=str(APP))
    return result


def upgrade_v25_text(source: str) -> str:
    """Saugiai prideda V25, palikdamas visas V24 korteles ir duomenis."""
    if "import upgrade_v24 as v25" in source:
        if all(s in source for s in ("v25.render_navigator", "GALIMYBIŲ CENTRAS · V25", "with TABS[7]:")):
            return source
        raise RuntimeError("Rastas dalinis V25 pakeitimas: saugumo sumetimais automatiškai neperrašoma")
    if "GALIMYBIŲ CENTRAS · V24" not in source or "id24.library_picker" not in source:
        raise RuntimeError("Nerasta pilnos V24 versijos – senų funkcijų neperrašome")
    base = source
    anchors = [
        ("from radar import idea_details_v24 as id24\n",
         "from radar import idea_details_v24 as id24\nimport upgrade_v24 as v25\n"),
        ('"🎯 GALIMYBĖS", "✨ IDĖJOS TRANSFORMATORIUS"',
         '"🎯 GALIMYBĖS", "🧭 UGDYMO TEMŲ NAVIGATORIUS", "✨ IDĖJOS TRANSFORMATORIUS"'),
    ]
    for old, new in anchors:
        if base.count(old) != 1:
            raise RuntimeError(f"Netikėtas V24 fragmentų skaičius ({base.count(old)}): {old[:70]}")
        base = base.replace(old, new, 1)
    found = re.findall(r"(?m)^with TABS\[(\d+)\]:", base)
    if found != list("0123456"):
        raise RuntimeError(f"Netikėta V24 skirtukų struktūra: {found}")
    base = re.sub(r"(?m)^with TABS\[(\d+)\]:", lambda m: f"with TABS[{int(m.group(1)) + (int(m.group(1)) >= 1)}]:", base)
    anchor = "with TABS[2]:\n"
    if base.count(anchor) != 1:
        raise RuntimeError("Nerasta vietos naujam V25 skirtukui")
    base = base.replace(anchor, "with TABS[1]:\n    v25.render_navigator(st, TODAY, catalog_products=cat.active_products(catalog))\n\n" + anchor, 1)
    base = base.replace("GALIMYBIŲ CENTRAS · V24", "GALIMYBIŲ CENTRAS · V25")
    base = base.replace('page_title="Protuoliuko galimybių centras · V24"',
                        'page_title="Protuoliuko galimybių centras · V25"')
    base = base.replace('"""PROTUOLIUKO GALIMYBIŲ CENTRAS V24', '"""PROTUOLIUKO GALIMYBIŲ CENTRAS V25')
    ast.parse(base, filename=str(APP))
    return base


def main():
    if not APP.is_file():
        raise SystemExit("Trūksta streamlit_app.py – šis failas skirtas esamai V24 GitHub saugyklai.")
    source = APP.read_text(encoding="utf-8")
    result = upgrade_v25_text(source)
    if result == source:
        print("V25 jau yra – duomenys neliesti")
        return
    tmp = APP.with_suffix(".v25.tmp")
    tmp.write_text(result, encoding="utf-8")
    tmp.replace(APP)
    print("V25 pritaikyta – ikimokyklinis, priešmokyklinis, 1–12 klasių navigatorius; V24 išsaugota")


if __name__ == "__main__":
    main()
