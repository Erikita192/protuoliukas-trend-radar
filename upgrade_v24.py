"""Protuoliuko galimybiu centras V25: konkrečios užduotys (turinio pataisa).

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


def ideas_for(topic: str, subject: str, age: str = "", grade: int = 0,
              level: str = "Mokyklinis ugdymas") -> list[str]:
    """Only real, topic-specific editorial examples; never fake 3 generic tasks."""
    if level == "Ikimokyklinis ugdymas":
        record = EARLY_CURATED.get((age, subject))
        return list(record[1]) if record and record[0] == topic else []
    if level == "Priešmokyklinis ugdymas":
        record = PRE_CURATED.get(subject)
        return list(record[1]) if record and record[0] == topic else []
    for name, examples in GRADE_CURATED.get(subject, {}).get(grade, []):
        if name == topic:
            return list(examples)
    band = _band_for(grade, subject)
    for name, examples in OTHER_CURATED.get(subject, {}).get(band, []):
        if name == topic:
            return list(examples)
    return []


def prompt_for(level: str, grade: str, subject: str, age: str, topic: str, examples: list[str],
               source_url: str, time_status: str) -> str:
    who = age if level == "Ikimokyklinis ugdymas" else grade or level
    return (f"Sukurk originalų, Lietuvoje ugdymui tinkamą pilną priemonių rinkinį.\n"
            f"Pakopa: {level}; klasė/grupė: {who}; dalykas/sritis: {subject}.\n"
            f"Tema: {topic}. Laiko patikimumas: {time_status}.\n"
            f"Oficialios programos šaltinis: {source_url}.\n"
            f"SVARBU: patikrink aktualią oficialios programos redakciją, neišgalvok konkrečios mokymo savaitės.\n"
            f"Pateik išbaigtą 24–40 užduočių rinkinį, suskirstytą į 3 sudėtingumo lygius, su teisingais atsakymais, klaidų taisymu, variacijomis.\n"
            f"Užduotys privalo remtis tikru šios temos turiniu: pateik skaičius, situacijas, atsakymus, veiksmus; nepervadink bendrinių šablonų.\n"
            f"Redakciniai pavyzdžiai, jei parengti (išplėtok savitai):\n" +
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



# Redakcinės, iš anksto parašytos konkrečios užduotys. Tai nėra oficialūs savaitiniai planai.
GRADE_CURATED = {'Geografija': {6: [('Žemėlapio ženklai',
                     ('Pagal legendą žemėlapyje suranda stotį, tiltą ir mišką; pažymi tris tinkamus ženklus.',
                      'Iš keturių sutartinių ženklų atpažįsta aukščio tašką ir vandens telkinį.',
                      'Pagal maršruto schemą nurodo, kuriame posūkyje reikia pereiti tiltą.')),
                    ('Mastelis ir atstumai',
                     ('Žemėlapyje 1 cm atitinka 2 km; išmatuoja 3,5 cm ir apskaičiuoja 7 km.',
                      'Palygina mastelius 1:10 000 ir 1:100 000, nustato, kuriame matyti daugiau detalių.',
                      'Pagal 1:50 000 mastelį 4 cm atstumą paverčia 2 km ir patikrina vienetus.'))],
                7: [('Europos geografija',
                     ('Tuščiame Europos žemėlapyje pažymi Baltijos jūrą, Alpes ir Pirėnų pusiasalį.',
                      'Pagal klimato diagramas atskiria Viduržemio jūros ir Šiaurės Europos vietoves.',
                      'Iš trijų valstybių kortelių atrenka dvi, turinčias sieną su Baltijos jūra.')),
                    ('Klimato juostos',
                     ('Pagal temperatūros ir kritulių diagramas atskiria tropinį ir vidutinių platumų '
                      'klimatą.',
                      'Žemėlapyje nuspalvina platumų juostas ir priskiria joms pateiktus klimato požymius.',
                      'Palygina dviejų miestų sausio ir liepos temperatūras, nusprendžia, kuriame didesnė '
                      'metinė amplitudė.'))],
                8: [('Pasaulio regionai',
                     ('Pagal tris duomenis – gyventojų tankį, klimatą ir ūkį – palygina du pasaulio '
                      'regionus.',
                      'Žemėlapyje pažymi Andų kalnus, Sacharą ir Himalajus, susieja su žemynais.',
                      'Iš pateiktų diagramų nustato, kuriame regione didesnė urbanizacijos dalis.')),
                    ('Migracija',
                     ('Iš migracijos rodyklių žemėlapyje nustato dvi išvykimo ir vieną atvykimo kryptį.',
                      'Pagal 500 atvykusiųjų ir 650 išvykusiųjų apskaičiuoja migracijos saldo −150.',
                      'Prie pateiktų situacijų priskiria ekonomines, politines ar aplinkos migracijos '
                      'priežastis.'))],
                9: [('Lietuvos geografinė padėtis',
                     ('Lietuvos žemėlapyje pažymi kaimynines valstybes ir Baltijos jūrą.',
                      'Pagal du miestus – Vilnių ir Klaipėdą – nustato, kuris arčiau Baltijos jūros.',
                      'Iš keturių geografinių teiginių atrenka neteisingą apie Lietuvos kaimynus ir jį '
                      'pataiso.')),
                    ('Lietuvos gamtiniai regionai',
                     ('Žemėlapyje atskiria Žemaičių aukštumą, Vidurio Lietuvos žemumą ir Baltijos pajūrį.',
                      'Pagal aukščio spalvų skalę palygina du Lietuvos reljefo profilius.',
                      'Iš trijų nuotraukų pasirenka, kuri labiausiai atitinka pajūrio kopų kraštovaizdį.'))],
                10: [('Globalizacija',
                      ('Pagal išgalvoto telefono gamybos grandinę keturiose šalyse sujungia žaliavas, '
                       'surinkimą ir pardavimą.',
                       'Palygina dvi prekybos diagramas ir nustato, kuriame regione didesnis eksportas.',
                       'Iš tiekimo grandinės kortelių parodo, kur gali sutrikti pristatymas užsidarius '
                       'vienam uostui.')),
                     ('Klimato kaita',
                      ('Iš 30 metų temperatūros grafiko nustato bendrą šiltėjimo tendenciją.',
                       'Palygina du anglies dioksido išmetimo scenarijus ir nurodo, kuriame kreivė kyla '
                       'greičiau.',
                       'Pagal potvynio rizikos žemėlapį atrenka du infrastruktūros apsaugos sprendimus.'))],
                11: [('Geografiniai tyrimai',
                      ('Pagal 10 matavimų lentelę sudaro kritulių stulpelinę diagramą ir apskaičiuoja '
                       'vidurkį.',
                       'Žemėlapyje pasirenka tris stebėjimo taškus upės taršos tyrimui ir pagrindžia vietas.',
                       'Palygina du duomenų šaltinius pagal metus, mastelį ir patikimumą.')),
                     ('Geopolitiniai regionai',
                      ('Palygina dviejų regionų prekybos ir transporto žemėlapius, išskiria bendrą '
                       'koridorių.',
                       'Pagal tris geopolitinio įvykio aprašus nustato galimas pasekmes energijos tiekimui.',
                       'Sukuria dviejų valstybių interesų schemą, aiškiai atskirdamas faktus ir '
                       'interpretacijas.'))],
                12: [('Regionų analizė',
                      ('Pagal BVP vienam gyventojui, gyvenimo trukmę ir urbanizaciją palygina du regionus.',
                       'Žemėlapyje ir diagramoje randa prieštaravimą tarp absoliutaus gyventojų skaičiaus ir '
                       'tankio.',
                       'Iš trijų vystymosi rodiklių parengia argumentuotą regiono aprašą, nurodydamas '
                       'duomenų ribas.')),
                     ('Aplinkosauga',
                      ('Pagal upės vandens kokybės lentelę nustato, kuriame matavimo taške didžiausia tarša.',
                       'Palygina trijų atliekų tvarkymo sprendimų poveikį pagal pateiktus rodiklius.',
                       'Žemėlapyje parenka vietą naujam žaliajam koridoriui, atsižvelgdamas į buveinių '
                       'jungtis.'))]},
 'Lietuvių kalba ir literatūra': {1: [('Garsai ir raidės',
                                       ('Prie paveikslėlio „lapė“ iš L, M ir S raidžių parenka pirmąją raidę '
                                        'L.',
                                        'Žodį „sala“ suskaido į keturis garsus ir kiekvienam padeda po '
                                        'akmenuką.',
                                        'Iš „namas“, „nosis“, „saulė“ atrenka du žodžius, prasidedančius N '
                                        'garsu.')),
                                      ('Skiemenų sudarymas',
                                       ('Iš skiemenų LA ir PĖ sudeda žodį „lapė“ pagal paveikslėlį.',
                                        'Žodyje „saulė“ pažymi du skiemenis SAU–LĖ.',
                                        'Iš trijų skiemenų MA, ŠI, NA sudėlioja „mašina“, papildydamas '
                                        'trūkstamą skiemenį.'))],
                                  2: [('Sakinių sudarymas',
                                       ('Iš kortelių „Katinas“, „miega“, „ant kilimo“ sudeda sakinį ir '
                                        'padeda tašką.',
                                        'Prie paveikslėlio, kuriame lyja, parenka sakinį „Lauke lyja“, o ne '
                                        '„Lauke sninga“.',
                                        'Sakinį „Mergaitė piešia“ išplečia žodžiais „spalvotą gėlę“.')),
                                      ('Teksto įvykių seka',
                                       ('Perskaitęs tris sakinius apie sėklos sodinimą sudėlioja '
                                        '„pasodino–palaistė–išdygo“.',
                                        'Randa sakinį, kuris netinka pasakojimo apie pamestą pirštinę '
                                        'pradžiai.',
                                        'Iš trijų paveikslėlių parenka istorijos pabaigą, kurioje daiktas '
                                        'surastas.'))],
                                  3: [('Teksto veikėjai',
                                       ('Perskaito trumpą pasakojimą apie berniuką, padėjusį draugui, ir '
                                        'pažymi jo poelgį.',
                                        'Pagal veikėjo žodžius „Aš pasidalysiu“ parenka savybę „dosnus“.',
                                        'Atskiria, ką veikėjas iš tiesų padarė, nuo to, ką apie jį spėja '
                                        'pasakotojas.')),
                                      ('Kalbos dalių pradmenys',
                                       ('Sakinyje „Žalias paukštis skrenda“ nuspalvina daiktavardį, būdvardį '
                                        'ir veiksmažodį.',
                                        'Iš žodžių „bėga“, „mėlynas“, „stalas“ atrenka veiksmą reiškiantį '
                                        'žodį.',
                                        'Prie daiktavardžio „namas“ parenka tinkamą būdvardį „aukštas“.'))],
                                  4: [('Pagrindinė mintis',
                                       ('Iš keturių sakinių teksto apie miško saugojimą pasirenka '
                                        'tinkamiausią pagrindinę mintį.',
                                        'Atskiria pasakojimo temą „draugystė“ nuo minties „draugui svarbu '
                                        'padėti“.',
                                        'Iš trijų pavadinimų parenka tą, kuris apibendrina tekstą, o ne vien '
                                        'vieną detalę.')),
                                      ('Tiesioginė kalba',
                                       ('Sakinyje „Mama pasakė: „Grįžk laiku!““ pažymi autoriaus žodžius ir '
                                        'tiesioginę kalbą.',
                                        'Iš dviejų dialogų pasirenka taisyklingai parašytą su brūkšniu.',
                                        'Pataiso trūkstamus skyrybos ženklus trumpame dviejų veikėjų '
                                        'pokalbyje.'))],
                                  5: [('Teksto tema',
                                       ('Perskaito 120 žodžių pasakojimą apie upelio valymą ir iš trijų '
                                        'variantų pasirenka jo temą.',
                                        'Tekste atskiria faktą „surinko penkis maišus šiukšlių“ nuo '
                                        'autoriaus vertinimo.',
                                        'Sugalvoja pavadinimą, apimantį visą pasakojimą, o ne tik pirmą '
                                        'pastraipą.')),
                                      ('Daiktavardžio formos',
                                       ('Sakinyje „Mokiniai eina į mokyklą“ nustato žodžio „mokyklą“ '
                                        'linksnį.',
                                        'Iš trijų formų „medis“, „medžio“, „medžiui“ parenka kilmininką.',
                                        'Suderina daiktavardžio linksnį sakinyje „Džiaugiuosi gražiu '
                                        '____“.'))],
                                  6: [('Veiksmažodžio vartojimas',
                                       ('Iš sakinio „Vakar vaikai žaidė kieme“ nustato veiksmažodžio laiką.',
                                        'Pakeičia „rašau“ į būtojo kartinio laiko formą „rašiau“.',
                                        'Tekste randa laiko nuoseklumo klaidą: „Vakar einu į mokyklą“.')),
                                      ('Teksto argumentai',
                                       ('Tekste apie bibliotekos lankymą atskiria teiginį nuo jį '
                                        'pagrindžiančio pavyzdžio.',
                                        'Iš trijų sakinių parenka argumentą teiginiui „Skaityti naudinga“.',
                                        'Randa argumentą, kuris neparemtas jokiu pateikto teksto faktu.'))],
                                  7: [('Sakinio sandara',
                                       ('Sakinyje „Vėjas nurimo, ir vaikai išėjo į lauką“ pažymi dvi '
                                        'gramatines dalis.',
                                        'Iš dviejų sakinių sudaro vieną sudėtinį, tinkamai parinkdamas '
                                        'jungtuką.',
                                        'Randa skyrybos klaidą prieš jungtuką pateiktame sudėtiniame '
                                        'sakinyje.')),
                                      ('Teksto stilius',
                                       ('Palygina pranešimą apie renginį ir asmeninį laišką, atpažįsta jų '
                                        'paskirtį.',
                                        'Paverčia šnekamą sakinį „Čia visai faina“ neutraliu informaciniu '
                                        'teiginiu.',
                                        'Iš trijų antraščių pasirenka tinkamiausią mokyklos naujienų '
                                        'straipsniui.'))],
                                  8: [('Argumentuotas rašymas',
                                       ('Teiginiui „Mokyklos kieme reikia daugiau medžių“ parenka du '
                                        'argumentus.',
                                        'Iš pastraipos išskiria teiginį, įrodymą ir išvadą.',
                                        'Pataiso argumentą, kuriame vietoj įrodymo pateiktas tik asmeninis '
                                        'įspūdis.')),
                                      ('Sakinio dalių ryšiai',
                                       ('Sakinyje „Rudenį vaikai parke rinko lapus“ pažymi veiksnį, tarinį '
                                        'ir aplinkybes.',
                                        'Pagal klausimus nustato, kurį žodį aiškina pažyminys.',
                                        'Palygina dvi sakinio sandaras ir nurodo, kaip pasikeitė '
                                        'akcentas.'))],
                                  9: [('Samprotavimo struktūra',
                                       ('Iš keturių pastraipų sudėlioja įžangą, argumentą, kontrargumentą ir '
                                        'išvadą.',
                                        'Teiginiui apie socialinius tinklus suformuluoja du skirtingus '
                                        'argumentus.',
                                        'Pateiktame samprotavime suranda loginį šuolį tarp argumento ir '
                                        'išvados.')),
                                      ('Literatūrinė interpretacija',
                                       ('Pagal trumpo kūrinio ištrauką nustato veikėjo vidinį konfliktą, '
                                        'cituodamas dvi vietas.',
                                        'Atskiria pasakotojo vertinimą nuo veikėjo kalbos.',
                                        'Palygina du galimus simbolio aiškinimus ir pagrindžia tekstu.'))],
                                  10: [('Literatūros kontekstai',
                                        ('Sujungia kūrinio ištraukos motyvą su pateikta istorinio '
                                         'laikotarpio informacija.',
                                         'Iš dviejų kontekstų parenka tą, kuris pagrįstai padeda suprasti '
                                         'veikėjo elgesį.',
                                         'Tekste pažymi vietas, kuriose atsispindi socialinės aplinkos '
                                         'įtaka.')),
                                       ('Argumentavimo strategijos',
                                        ('Iš trijų argumentų atpažįsta pagrįstą faktais ir paremtą vien '
                                         'emocija.',
                                         'Pagal pateiktą kontrargumentą suformuluoja atsakymą, išlaikydamas '
                                         'pagarbų toną.',
                                         'Pataiso pastraipą, kurioje išvada negrįžta prie pradinio '
                                         'teiginio.'))],
                                  11: [('Literatūros epochos',
                                        ('Pagal trijų tekstų ištraukas palygina romantizmo ir realizmo '
                                         'raiškos požymius.',
                                         'Laiko juostoje susieja kūrinių parašymo laikotarpius su istoriniu '
                                         'kontekstu.',
                                         'Atskiria literatūros epochos požymį nuo atsitiktinės teksto '
                                         'detalės.')),
                                       ('Analitinis rašinys',
                                        ('Pagal ištrauką suformuluoja analitinį teiginį apie veikėjo '
                                         'pasirinkimą.',
                                         'Sujungia citatą su komentaru, paaiškinančiu, ką ji įrodo.',
                                         'Pataiso pastraipą, kurioje pateikta citata, bet nėra jos '
                                         'analizės.'))],
                                  12: [('Kūrinio interpretacija',
                                        ('Palygina dvi ištraukas pagal laisvės motyvą ir parenka tekstinius '
                                         'įrodymus.',
                                         'Iš pateiktų interpretacijų atrenka tą, kuri geriau remiasi kūrinio '
                                         'detalėmis.',
                                         'Paaiškina, kaip pasakotojo perspektyva keičia skaitytojo požiūrį į '
                                         'konfliktą.')),
                                       ('Probleminis rašinys',
                                        ('Probleminiam klausimui „Ar žmogus visada atsakingas už '
                                         'pasirinkimą?“ suformuluoja dvi pozicijas.',
                                         'Pagal du literatūrinius pavyzdžius sukuria argumentų planą, '
                                         'vengdamas siužeto atpasakojimo.',
                                         'Įvertina išvados pastraipą ir pataiso vietą, kurioje atsirado '
                                         'naujas nepagrįstas argumentas.'))]},
 'Matematika': {1: [('Skaičiai iki 20',
                     ('Ant boružės sparnų yra 8 ir 5 taškeliai: vaikas suskaičiuoja, kiek jų iš viso, ir '
                      'parenka skaičiaus kortelę 13.',
                      'Ekrane 14 obuolių: perkelia 10 į vieną dėžutę, likusius 4 į kitą ir sudaro 14 = 10 + '
                      '4.',
                      'Iš skaičių 9, 12 ir 16 suranda, kuris yra tarp 11 ir 15, ir pastato jį ant skaičių '
                      'tiesės.')),
                    ('Sudėtis ir atimtis',
                     ('Ant šakos sėdi 6 paukščiai, atskrenda dar 3: vaikas prideda paukščius ir pasirenka 9.',
                      'Iš 12 balionų 4 nuskrenda: perbraukia keturis ir suskaičiuoja likusius 8.',
                      'Iš trijų paveikslėlių pasirenka, kuris rodo veiksmą 7 + 5, o kuris – 12 − 5.'))],
                2: [('Dviženkliai skaičiai',
                     ('Iš dviejų dešimčių lazdelių ir septynių kubelių sudeda 27 ir įrašo skaičių.',
                      'Sukeičia vietomis 36 skaitmenis ir palygina, kuo skiriasi 36 ir 63.',
                      'Skaičių 48 išskaido į 40 + 8, tada suranda kitą išskaidymą 30 + 18.')),
                    ('Daugybos prasmė',
                     ('Į keturias lėkštes sudeda po tris sausainius ir užrašo 3 + 3 + 3 + 3 = 12.',
                      'Iš 15 žvaigždučių sudaro penkias vienodas grupes ir pasirenka veiksmą 5 × 3.',
                      'Randa klaidą: prie trijų dėžučių po keturis pieštukus parašyta 3 × 5 = 15; pataiso į '
                      '12.'))],
                3: [('Daugyba ir dalyba',
                     ('Keturiems vaikams po lygiai padalija 24 lipdukus; kiekvienam tenka po 6.',
                      'Trūkstamą skaičių įrašo į 7 × □ = 42, tikrindamas daugybos lentele.',
                      'Palygina 36 : 6 ir 36 : 4, paaiškina, kodėl pirmasis dalmuo mažesnis.')),
                    ('Trupmena kaip dalis',
                     ('Iš 8 vienodų picos gabalėlių nuspalvina 3 ir pažymi 3/8.',
                      'Dviejose figūrose parodo 1/2 ir 1/4; pasirenka, kuri dalis didesnė.',
                      'Randa netaisyklingai padalytą „pusę“ – vienas iš dviejų gabalų aiškiai didesnis – ir '
                      'pataiso.'))],
                4: [('Veiksmai su didesniais skaičiais',
                     ('Apskaičiuoja 2 350 + 1 475 ir iš trijų atsakymų pasirenka 3 825.',
                      'Iš 6 000 atima 2 480 ir išskaido skaičiavimą į tūkstančius, šimtus ir dešimtis.',
                      'Randa neteisingą pernešimą stulpeliu sudedant 1 768 ir 459; pataiso žingsnį.')),
                    ('Trupmenos',
                     ('Skaičių tiesėje nuo 0 iki 1 pažymi 1/4, 1/2 ir 3/4.',
                      'Dvi 8 dalių juostas nuspalvina kaip 2/8 ir 4/8, palygina dalis.',
                      'Iš paveikslėlių parenka, kuriame nuspalvinta 3/6, o kuriame – 3/8.'))],
                5: [('Natūralieji skaičiai',
                     ('Iš skaitmenų 2, 0, 7, 5 sudaro didžiausią keturženklį skaičių 7 520.',
                      'Skaičių 48 305 išskaido pagal skyrius: 40 000 + 8 000 + 300 + 5.',
                      'Palygina dviejų miestų gyventojų skaičius 18 950 ir 19 085; nustato skirtumą.')),
                    ('Paprastosios trupmenos',
                     ('Dvi vienodo dydžio juostos padalytos į 6 ir 3 dalis: mokinys parodo, kodėl 2/6 = 1/3.',
                      'Surikiuoja 1/2, 3/4 ir 2/3 nuo mažiausios iki didžiausios, naudodamas skaičių tiesę.',
                      'Iš 24 saldainių 1/4 skiria draugui: apskaičiuoja 6 ir paaiškina dalijimą į lygias '
                      'grupes.'))],
                6: [('Procentų pradmenys',
                     ('Iš 200 taškų surenka 25 %: apskaičiuoja 50 ir nuspalvina ketvirtį juostos.',
                      'Parduotuvėje 40 € kuprinei taikoma 10 % nuolaida: nustato naują kainą 36 €.',
                      'Palygina 1/2, 0,5 ir 50 % ir parodo, kodėl visi trys užrašai reiškia tą patį.')),
                    ('Santykiai ir proporcijos',
                     ('Sulčių receptui reikia 2 dalių sirupo ir 5 dalių vandens: iš 14 stiklinių dalių '
                      'nustato 4 ir 10.',
                      'Žemėlapyje 1 cm atitinka 2 km: 4,5 cm atstumą paverčia į 9 km.',
                      'Patikrina, ar santykiai 3:4 ir 6:8 yra lygiaverčiai, naudodamas spalvotų langelių '
                      'tinklelį.'))],
                7: [('Neigiamieji skaičiai',
                     ('Temperatūra nuo −4 °C pakyla 7 laipsniais: rodykle ant tiesės nueina iki +3 °C.',
                      'Nustato, kuris skaičius didesnis: −2 ar −8, ir paaiškina atstumą iki nulio.',
                      'Nardytojas yra −6 m gylyje, pakyla 4 m: pažymi naują aukštį −2 m.')),
                    ('Algebrinės išraiškos',
                     ('Bilietas kainuoja x eurų, o trys bilietai ir 2 € mokestis – 3x + 2; parenka teisingą '
                      'reiškinį.',
                      'Kai a = 4, apskaičiuoja 2a + 7 = 15.',
                      'Ištaisęs 5x + 3x = 8x, randa klaidą teiginyje 5x + 3 = 8x.'))],
                8: [('Tiesinės funkcijos',
                     ('Pagal y = 2x + 1 sudaro taškų (0;1), (1;3), (2;5) lentelę.',
                      'Iš dviejų grafikų pasirenka, kuris atitinka taksi kainą 3 € + 2 € už kilometrą.',
                      'Grafike pažymi, kur tiesė y = −x + 4 kerta y ašį.')),
                    ('Lygčių sistemos',
                     ('Kavinėje arbata ir bandelė kainuoja 5 €, dvi arbatos ir bandelė – 8 €: sudaro sistemą '
                      'ir randa arbatos kainą 3 €.',
                      'Grafike randa tiesių y = x + 1 ir y = −x + 5 susikirtimo tašką (2;3).',
                      'Patikrina, ar pora x = 2, y = 3 tenkina abi pateiktas lygtis.'))],
                9: [('Kvadratinės funkcijos',
                     ('Sudaro y = x² − 4 reikšmių lentelę, kai x = −2, −1, 0, 1, 2.',
                      'Iš grafiko nustato parabolės y = (x − 2)² viršūnę (2;0).',
                      'Palygina y = x² ir y = x² + 3 grafikus, nustato poslinkį 3 vienetais aukštyn.')),
                    ('Nelygybės',
                     ('Nelygybės 3x + 2 > 11 sprendinius pažymi skaičių tiesėje (x > 3).',
                      'Parenka sveikuosius x, kurie tenkina −2 ≤ x < 3.',
                      'Randa klaidą sprendžiant −2x > 6, kai mokinys nepakeitė nelygybės ženklo.'))],
                10: [('Trigonometrija',
                      ('Stačiajame trikampyje, kai priešpriešinis statinis 3, o įžambinė 5, nustato sin α = '
                       '3/5.',
                       'Iš 30° kampo ir 10 m įžambinės apskaičiuoja priešpriešinį statinį 5 m.',
                       'Pagal stačiojo trikampio brėžinį atskiria sin, cos ir tg santykius.')),
                     ('Funkcijų grafikai',
                      ('Nustato, kur funkcijos y = x² − 9 grafikas kerta x ašį (−3 ir 3).',
                       'Pagal du grafikus parenka, kuris rodo tiesinį, o kuris – kvadratinį augimą.',
                       'Iš grafiko perskaito funkcijos didėjimo ir mažėjimo intervalus.'))],
                11: [('Sekos',
                      ('Sekai 3, 7, 11, 15 nustato skirtumą d = 4 ir parašo penktą narį 19.',
                       'Geometrinėje sekoje 2, 6, 18, 54 nustato vardiklį q = 3.',
                       'Palygina, kiek išaugs 100 € suma kasmet pridedant 10 € ir kasmet didinant 10 %.')),
                     ('Trigonometrinės funkcijos',
                      ('Pagal vienetinį apskritimą nurodo sin 0° = 0 ir cos 0° = 1.',
                       'Palygina sin x ir sin(x − π/2) grafikus, nustato poslinkį.',
                       'Nurodo sinuso funkcijos periodą 2π ir amplitudę 1 pateiktame grafike.'))],
                12: [('Išvestinės taikymas',
                      ('Funkcijai f(x) = x² − 6x randa kritinį tašką x = 3 ir nustato minimumą.',
                       'Judėjimo keliui s(t) = t² + 2t apskaičiuoja momentinį greitį t = 3.',
                       'Pagal išvestinės ženklų lentelę nustato funkcijos didėjimo ir mažėjimo intervalus.')),
                     ('Integralų pradmenys',
                      ('Apskaičiuoja ∫ nuo 0 iki 2 funkcijos 2x dx ir interpretuoja plotą 4.',
                       'Palygina stačiakampių sumas po y = x grafiku intervale [0;2].',
                       'Randa pirmykštę funkcijai f(x) = 3x² ir patikrina išvesdamas.'))]},
 'Muzika': {1: [('Garsų aukštis',
                 ('Išgirsta du mokytojo sugrotus garsus ir pasirenka, kuris aukštesnis – pirmasis ar '
                  'antrasis.',
                  'Pagal tris garsus „žemas–aukštas–žemas“ sudėlioja tris rodykles ↓ ↑ ↓.',
                  'Iš paveikslėlių parenka mažą varpelį, kurio garsas dažniausiai aukštesnis už didelio '
                  'varpo garsą.')),
                ('Ritmo atkartojimas',
                 ('Pakartoja plojimais ritmą „ploju–ploju–pauzė–ploju“.',
                  'Keturiuose langeliuose sudėlioja plojimo ir tylos ženklus pagal išgirstą ritmą.',
                  'Iš dviejų ritmų suranda tą, kuriame pauzė yra antroje, o ne trečioje vietoje.'))],
            2: [('Ritmo piešiniai',
                 ('Pagal ritmą „ta ta ti-ti ta“ sudėlioja dvi ketvirtines, dvi aštuntines ir ketvirtinę.',
                  'Paklauso ritminės sekos ir parenka ją iš trijų užrašytų variantų.',
                  'Nurodo, kuriame iš dviejų ritmų pasikeitė paskutinės dvi trukmės.')),
                ('Instrumentų garsai',
                 ('Paklauso fleitos, būgno ir smuiko garso pavyzdžių ir sujungia su instrumentų '
                  'paveikslėliais.',
                  'Atpažįsta, kuris garsas yra mušamasis, o kuris – pučiamasis.',
                  'Iš trijų įrašų išrenka tą, kuriame girdėti tik styginis instrumentas.'))],
            3: [('Metriniai akcentai',
                 ('Klausydamas 3/4 metro išgirsta stiprų pirmąjį dūžį ir pažymi jį spalva.',
                  'Palygina 2/4 ir 3/4 metro plojimus, suskaičiuoja, kiek dūžių kartojasi iki akcento.',
                  'Randa netaisyklingą keturių dūžių grupę, kurioje akcentas pažymėtas antroje vietoje.')),
                ('Melodijos kryptis',
                 ('Klausydamas trijų garsų „do–mi–sol“ parodo aukštyn kylančią melodijos liniją.',
                  'Iš natų sekos „sol–mi–do“ pasirenka žemyn leidžiantįsi grafą.',
                  'Palygina dvi melodijas ir nurodo, kurioje vidurinis garsas aukščiausias.'))],
            4: [('Natų ir pauzių trukmės',
                 ('Sukomplektuoja 4/4 taktą iš dviejų ketvirtinių ir vienos pusinės natos.',
                  'Iš trijų taktų pasirenka tą, kuriame ketvirtinė pauzė užima vieną dūžį.',
                  'Pataiso 4/4 taktą, kuriame sudėtos penkios ketvirtinės natos.')),
                ('Instrumentų šeimos',
                 ('Suskirsto smuiką, violončelę, fleitą ir trimitą į styginius bei pučiamuosius.',
                  'Paklauso klarneto ir smuiko tembrų ir parenka instrumentų šeimas.',
                  'Randa netinkamą instrumentą: tarp trijų styginių įdėtas būgnas.'))],
            5: [('Ritmas ir metras',
                 ('Iš ketvirtinių ir aštuntinių natų sudeda taisyklingą 4/4 taktą: dvi ketvirtinės ir '
                  'keturios aštuntinės.',
                  'Palygina 3/4 ir 4/4 taktų pavyzdžius, suskaičiuoja stipriuosius dūžius ir parenka metro '
                  'žymą.',
                  'Randa 4/4 takte penktą perteklinį ketvirtinės trukmės dūžį ir pataiso ritmą.')),
                ('Melodijos motyvai',
                 ('Iš trijų natų „do–re–mi“ sudaro motyvą, paskui jį pakartoja aukščiau „re–mi–fa“.',
                  'Dviejose keturių natų melodijose pažymi pasikartojantį trijų natų fragmentą.',
                  'Iš trijų trumpų motyvų parenka tą, kuris baigiasi aukščiau nei prasideda.'))],
            6: [('Muzikos formos',
                 ('Išklausęs A–B–A sandaros tris atkarpas pažymi, kuri dalis sugrįžta.',
                  'Sukeičia vietomis korteles A, B, A ir A, A, B, kad atskirtų ternarinę ir kitą sandarą.',
                  'Išgirdęs skirtingas kūrinio dalis nuspalvina schemą A–B–A, kai vidurinė dalis '
                  'kontrastinga.')),
                ('Instrumentų tembrai',
                 ('Klausydamas to paties garso, atlikto fleita ir klarnetu, atskiria du tembrus.',
                  'Prie trijų garso įrašų priskiria „styginis“, „pučiamasis“ arba „mušamasis“.',
                  'Nustato, kuris instrumentas pasikeitė pakartotame trijų garsų rinkinyje.'))],
            7: [('Muzikos stiliai ir epochos',
                 ('Palygina baroko ir romantizmo laikotarpio muzikos ištraukas pagal instrumentų sudėtį bei '
                  'dinamiką.',
                  'Trijų kūrinių korteles su kompozitorių vardais susieja su epochos laiko juosta.',
                  'Pagal pateiktą kūrinio aprašą nurodo du požymius, leidžiančius jį priskirti barokui.')),
                ('Daugiabalsiškumas',
                 ('Dviejų balsų melodijos schemoje skirtingomis spalvomis pažymi, kada balsai skamba kartu.',
                  'Paklauso kanono pradžios ir nustato, po kiek dūžių įstoja antrasis balsas.',
                  'Palygina unisoną ir dvibalsį dainavimą, nurodo girdimą skirtumą.'))],
            8: [('Muzikos technologijos',
                 ('Virtualioje laiko juostoje sudėlioja 4 taktų ritmą, naudodamas būgno ir plojimo takelius.',
                  'Iš dviejų įrašų atpažįsta, kuriame naudotas aidas (reverb).',
                  'Pakeičia įrašo tempą nuo 80 iki 100 BPM ir palygina trukmę bei pojūtį.')),
                ('Populiariosios muzikos žanrai',
                 ('Išgirdęs tris trumpas ištraukas susieja repo, roko ir elektroninės muzikos požymius su '
                  'pavyzdžiais.',
                  'Palygina akustinį ir elektroninį būgno skambesį, nurodo girdimus požymius.',
                  'Pagal ritmo, instrumentų ir vokalo korteles sukuria dviejų žanrų palyginimo lentelę.'))],
            9: [('Muzikos istorija',
                 ('Laiko juostoje sudėlioja Renesansą, baroką, klasicizmą ir romantizmą chronologine seka.',
                  'Pagal orkestro sudėtį ir pateiktą kūrinio aprašą susieja ištrauką su istoriniu '
                  'laikotarpiu.',
                  'Iš trijų kompozitorių kortelių atrenka vieną, kurio veiklos laikotarpis neatitinka '
                  'nurodytos epochos.')),
                ('Kūrinio struktūra',
                 ('Klausydamas dainos pažymi įžangą, posmą, priedainį ir pabaigą laiko juostoje.',
                  'Dviejose struktūrose A–B–A ir A–B–C nurodo pasikartojančias dalis.',
                  'Iš pateikto 90 sekundžių įrašo laiko žymų nustato, kiek truko priedainis.'))],
            10: [('Interpretacijų palyginimas',
                  ('Išklauso tą pačią melodiją 72 BPM ir 104 BPM, palygina nuotaiką ir tempą.',
                   'Iš dviejų atlikimų nustato, kurioje frazėje atlikėjas pasirinko crescendo.',
                   'Parengia 3 kriterijų – tempo, dinamikos, artikuliacijos – palyginimo lentelę.')),
                 ('Šiuolaikinė muzika',
                  ('Pagal trumpą minimalistinį motyvą sudėlioja keturias variacijas, kiekvieną kartą '
                   'pakeisdamas vieną garsą.',
                   'Atpažįsta netradicinio garso šaltinį tarp įrašų su popieriumi, stikline ir styginiu '
                   'instrumentu.',
                   'Palygina akustinį ir elektroninį garso sluoksnius viename kūrinyje.'))],
            11: [('Muzikos kalbos analizė',
                  ('Partitūros fragmente pažymi moduliacijos užuominas ir harmoninį posūkį.',
                   'Pagal dviejų temų ritminius kontūrus nustato, kuri iš jų transformuota.',
                   'Palygina dviejų frazių kadencijų pojūtį – užbaigtumą ir neužbaigtumą.')),
                 ('Epochų kūriniai',
                  ('Palygina baroko ir klasicizmo kūrinių frazavimo ypatybes pagal dvi ištraukas.',
                   'Laiko juostoje susieja kompozitoriaus veiklos metus su istoriniu muzikos laikotarpiu.',
                   'Išgirdęs kūrinį išskiria du požymius, pagrindžiančius siūlomą epochos priskyrimą.'))],
            12: [('Muzikos interpretacija',
                  ('Palygina tris to paties kūrinio atlikimus pagal tempo rubato, dinamiką ir frazavimą.',
                   'Iš pateiktos partitūros parengia dvi skirtingas interpretacijas ir pagrindžia '
                   'pasirinkimą.',
                   'Pagal garso įrašo laiko žymas pažymi dvi vietas, kuriose keičiasi atlikimo '
                   'intensyvumas.')),
                 ('Autorinis projektas',
                  ('Sukuria 16 taktų kompozicijos planą su A ir B dalimis bei numatyta kulminacija.',
                   'Pateikia trijų instrumentų aranžuotės schemą, nurodo, kuris atlieka melodiją ir '
                   'akompanimentą.',
                   'Pagal kontrolinį sąrašą įvertina, ar kūrinio įžanga, plėtotė ir pabaiga aiškiai '
                   'atskiriamos.'))]}}

EARLY_CURATED = {('2–3 m.', 'Aš ir bendruomenė'): ('Mano emocijų veidukai',
                                   ('Prie linksmo veiduko prideda besišypsantį meškiuką.',
                                    'Iš dviejų veidukų parenka liūdną pagal trumpą situaciją „dingo '
                                    'kamuoliukas“.',
                                    'Rodo, kurį veiduką atitinka džiaugsmingai šokinėjantis kiškutis.')),
 ('2–3 m.', 'Aš kalbų pasaulyje'): ('Kas skleidžia garsą?',
                                    ('Išgirdęs „mū“ paliečia karvės, o ne katės paveikslėlį.',
                                     'Sujungia šuns „au“ garsą su šuniuko iliustracija.',
                                     'Iš dviejų gyvūnų parenka tą, kurį įvardija suaugęs.')),
 ('2–3 m.', 'Kuriu ir išreiškiu'): ('Spalvoti antspaudukai',
                                    ('Apskritu antspaudu ant balto lapo padaro tris spalvotus taškus.',
                                     'Iš dviejų formų pasirenka tokią pat kaip parodytas antspaudas.',
                                     'Geltonus ir raudonus taškus sudėlioja pakaitomis pagal pavyzdį.')),
 ('2–3 m.', 'Mūsų sveikata ir gerovė'): ('Nusiplauk rankytes',
                                         ('Vaikas ant piešto delno pirštuku nuvalo tris matomas dėmeles.',
                                          'Iš dviejų paveikslėlių parenka muilą, o ne šuką, rankoms plauti.',
                                          'Vandens lašelius nutempia ant rankų, paskui ant rankšluosčio.')),
 ('2–3 m.', 'Tyrinėju ir pažįstu aplinką'): ('Didelis ar mažas?',
                                             ('Iš dviejų obuolių paliečia didesnį.',
                                              'Didelį kamuolį nutempia į didelę dėžę, mažą – į mažą.',
                                              'Iš trijų skirtingų gyvūnų paveikslėlių parenka mažiausią.')),
 ('3–4 m.', 'Aš ir bendruomenė'): ('Padėk draugui',
                                   ('Paveikslėlyje vaikui nukritus žaislui parenka pagalbos veiksmą.',
                                    'Iš trijų kortelių atskiria „paprašau“, „atimu“ ir „pasiūlau '
                                    'pasikeisti“.',
                                    'Sujungia liūdną personažą su paguodos veiksmu.')),
 ('3–4 m.', 'Aš kalbų pasaulyje'): ('Mažųjų pasakojimų paveikslėliai',
                                    ('Iš trijų paveikslėlių sudėlioja „berniukas rado–pakėlė–parnešė '
                                     'kamuolį“.',
                                     'Pagal sakinį „katė miega ant kėdės“ pasirenka tinkamą vaizdą.',
                                     'Iš keturių paveikslėlių parenka du, kuriuose vaikai atlieka tą patį '
                                     'veiksmą.')),
 ('3–4 m.', 'Kuriu ir išreiškiu'): ('Sukurk raštą',
                                    ('Iš raudono apskritimo ir mėlyno trikampio tęsia seką ABAB.',
                                     'Iš trijų antspaudų parenka tinkamą trūkstamą formą.',
                                     'Sukuria savo keturių elementų raštą ir parodo, kuri dalis kartojasi.')),
 ('3–4 m.', 'Mūsų sveikata ir gerovė'): ('Kada plauname rankas?',
                                         ('Iš trijų situacijų parenka „po tualeto“ ir „prieš valgį“.',
                                          'Sudėlioja paveikslėlius „sušlapinti–muiluoti–nuplauti“.',
                                          'Randa rankų plovimo sekos paveikslėlį, kuriame pamirštas '
                                          'muilas.')),
 ('3–4 m.', 'Tyrinėju ir pažįstu aplinką'): ('Kas plaukia, kas skęsta?',
                                             ('Prie medinio pagaliuko parenka spėjimą „plauks“.',
                                              'Po tikro bandymo paveikslėlius „akmuo“ ir „kamštis“ padeda į '
                                              'tinkamas grupes.',
                                              'Iš trijų daiktų parenka, kurį dar norėtų patikrinti vandens '
                                              'inde.')),
 ('4–5 m.', 'Aš ir bendruomenė'): ('Susitarkime žaisdami',
                                   ('Dviem vaikams norint vieno žaislo parenka eilės laukimo sprendimą.',
                                    'Iš situacijų atrenka, kada prieš apkabinant draugą reikia paklausti.',
                                    'Sudėlioja trijų veiksmų konfliktų sprendimo seką: '
                                    'sustok–pasakyk–susitark.')),
 ('4–5 m.', 'Aš kalbų pasaulyje'): ('Kas nutiko pirmiau?',
                                    ('Keturių paveikslėlių istorijoje apie lietų sudėlioja įvykius '
                                     'chronologiškai.',
                                     'Pagal iliustraciją pasako, kas galėjo nutikti prieš pavaizduotą '
                                     'akimirką.',
                                     'Iš dviejų sakinių parenka tiksliau apibūdinantį veikėjo poelgį.')),
 ('4–5 m.', 'Kuriu ir išreiškiu'): ('Kūrybinės formų istorijos',
                                    ('Iš apskritimo, kvadrato ir trikampio sudėlioja namo siluetą.',
                                     'Iš keturių spalvų sukuria pasikartojantį ornamentą AABB.',
                                     'Pakeitęs vieną figūrą paaiškina, kuo pasikeitė sukurtas paveikslas.')),
 ('4–5 m.', 'Mūsų sveikata ir gerovė'): ('Sveikų įpročių detektyvai',
                                         ('Iš šešių situacijų suskirsto naudingus ir žalingus higienos '
                                          'įpročius.',
                                          'Sudaro keturių žingsnių rankų plovimo veiksmų planą.',
                                          'Paveikslėlyje randa tris klaidas: nešvarios rankos prie maisto, '
                                          'nenaudotas muilas, nešluostytos rankos.')),
 ('4–5 m.', 'Tyrinėju ir pažįstu aplinką'): ('Mažųjų tyrėjų laboratorija',
                                             ('Iš trijų medžiagų spėja, kuri sugeria vandenį, tada palygina '
                                              'su bandymo rezultatu.',
                                              'Sudaręs trijų bandymų lentelę pažymi „plaukė“ arba „skendo“.',
                                              'Iš dviejų eksperimentų nuotraukų nurodo, kuris kintamasis '
                                              'pasikeitė.'))}

PRE_CURATED = {'Gamtamokslinis ugdymas': ('Mažųjų tyrėjų klausimai',
                            ('Pagal sėklos augimo keturias iliustracijas sudėlioja teisingą seką.',
                             'Spėja, kuris iš trijų daiktų plauks, ir pažymi bandymo rezultatą.',
                             'Palygina du augalus – laistytą ir nelaistytą – ir nurodo pastebėtą skirtumą.')),
 'Kalbinis ugdymas': ('Žodžių ir garsų laboratorija',
                      ('Iš žodžių „sala“, „sūris“, „lapė“ atrenka du su pirmuoju S garsu.',
                       'Pagal keturis paveikslėlius sudėlioja trijų sakinių pasakojimą.',
                       'Žodyje „lapė“ suskaičiuoja garsus ir pažymi juos langeliuose.')),
 'Matematinis ugdymas': ('Skaičių takelis',
                         ('Skaičių tiesėje nuo 0 iki 10 užpildo trūkstamus 4 ir 7.',
                          'Iš 8 sagų sudaro dvi grupes po 4 ir paaiškina lygybę.',
                          'Iš trijų figūrų atpažįsta kvadratą ir nurodo jo keturias kraštines.')),
 'Meninis ugdymas': ('Spalvų ir ritmo dirbtuvės',
                     ('Iš dviejų spalvų sukuria pakartojamą ornamentą ABAB.',
                      'Pagal ritmą „ploju–tupiu–ploju“ sudėlioja veiksmų simbolius.',
                      'Iš trijų muzikos ištraukų pasirenka tą, kuri labiausiai tinka lėtam judesiui, ir '
                      'parodo kodėl.')),
 'Sveikatos ir fizinis ugdymas': ('Saugūs judesiai',
                                  ('Iš trijų situacijų parenka saugų perėjimą per gatvę per perėją.',
                                   'Pagal keturių judesių korteles sudėlioja mankštos seką.',
                                   'Iš dviejų paveikslėlių parenka taisyklingą rankų plovimo veiksmą prieš '
                                   'valgį.')),
 'Visuomeninis ugdymas': ('Mūsų bendruomenės žemėlapis',
                          ('Sujungia ugniagesio, gydytojo ir bibliotekininko paveikslėlius su darbo '
                           'vietomis.',
                           'Paveikslėlių sekoje sudėlioja dienos veiklas „rytas–diena–vakaras“.',
                           'Iš trijų situacijų parenka, kada būtina kreiptis į suaugusįjį pagalbos.'))}

OTHER_CURATED = {'Anglų kalba': {'1-4': [('My classroom',
                          ('Išgirdęs „pencil“ parenka pieštuką iš trijų daiktų.',
                           'Prie paveikslėlių „book“, „chair“, „bag“ priskiria tinkamus žodžius.',
                           'Iš trijų trumpų sakinių pasirenka „This is my bag“ prie kuprinės vaizdo.')),
                         ('Daily routines',
                          ('Pagal „I get up“, „I eat breakfast“, „I go to school“ sudėlioja dienos seką.',
                           'Iš trijų laikrodžių parenka, kuris rodo „seven o’clock“.',
                           'Prie paveikslėlio apie miegą priskiria „go to bed“.'))],
                 '5-8': [('Past simple detective',
                          ('Iš sakinio „Yesterday she go to school“ pataiso „go“ į „went“.',
                           'Pagal keturių paveikslėlių istoriją sudaro tris sakinius būtuoju laiku.',
                           'Iš trijų klausimų parenka taisyklingą „Did you see the film?“.')),
                         ('Travel dialogues',
                          ('Pagal stoties schemą užpildo dialogą „Where is platform two?“.',
                           'Iš trijų frazių parenka mandagų bilieto prašymą.',
                           'Pagal tvarkaraštį atsako, kuris traukinys išvyksta 14:35.'))],
                 '9-12': [('Argumentative writing',
                           ('Teiginiui apie nuotolinį mokymąsi parenka du anglų kalba suformuluotus '
                            'argumentus.',
                            'Iš keturių jungiamųjų frazių parenka „however“ kontrargumentui.',
                            'Pataiso pastraipą, kurioje išvada nesusijusi su pradiniu teiginiu.')),
                          ('Media literacy in English',
                           ('Palygina dvi antraštes ir atpažįsta sensacingą formuluotę.',
                            'Iš pateikto straipsnio atskiria faktą nuo autoriaus nuomonės.',
                            'Pagal šaltinio aprašą įvertina publikavimo datą ir patikimumą.'))]},
 'Biologija': {'7-8': [('Ląstelės sandara',
                        ('Prie augalinės ląstelės schemos priskiria branduolį, sienelę ir vakuolę.',
                         'Iš dviejų ląstelių paveikslėlių nustato, kuri turi chloroplastų.',
                         'Randa klaidą schemoje, kur gyvūninei ląstelei priskirta ląstelės sienelė.')),
                       ('Mitybos grandinės',
                        ('Iš žolės, žiogo, varlės ir gandro sudėlioja mitybos grandinę.',
                         'Pašalinus varlę iš schemos numato, kurių organizmų galėtų padaugėti.',
                         'Atskiria gamintoją nuo vartotojo pagal pateiktus organizmus.'))],
               '9-12': [('Genetikos uždaviniai',
                         ('Pagal Aa × Aa kryžminimą sudaro Punnetto kvadratą ir nustato genotipų santykį.',
                          'Iš trijų teiginių atskiria genotipą nuo fenotipo.',
                          'Pagal pateiktą šeimos požymių schemą nusprendžia, kokių išvadų daryti negalima.')),
                        ('Ekosistemos duomenys',
                         ('Pagal dviejų rūšių gausos grafiką nustato pokyčio tendenciją.',
                          'Iš pateikto mitybos tinklo išskiria tris trofinius lygius.',
                          'Palygina dvi buveinių apsaugos priemones pagal pateiktus rezultatus.'))]},
 'Chemija': {'7-8': [('Atomų ir molekulių modeliai',
                      ('Iš spalvotų rutuliukų sudeda H₂O modelį: du vandenilio ir vieną deguonies atomą.',
                       'Iš trijų modelių parenka CO₂ molekulę.',
                       'Randa klaidą schemoje, kur vandens molekulėje pavaizduoti trys vandenilio atomai.')),
                     ('Medžiagų mišiniai',
                      ('Pagal smėlio, druskos ir vandens mišinį sudėlioja atskyrimo etapus.',
                       'Iš trijų būdų parenka filtravimą netirpioms dalelėms.',
                       'Atskiria gryną medžiagą nuo mišinio pagal pavyzdžius.'))],
             '9-12': [('Cheminių reakcijų lygtys',
                       ('Subalansuoja H₂ + O₂ → H₂O iki 2H₂ + O₂ → 2H₂O.',
                        'Pagal lygtį suskaičiuoja atomus kairėje ir dešinėje.',
                        'Randa klaidą reakcijoje, kur koeficientas pakeistas indeksu.')),
                      ('Tirpalo koncentracija',
                       ('Apskaičiuoja masės dalį, kai 10 g druskos ištirpinta 90 g vandens.',
                        'Palygina du 5 % ir 10 % tirpalus, nustato koncentruotesnį.',
                        'Pagal norimą koncentraciją apskaičiuoja, kiek vandens pridėti prie tirpalo.'))]},
 'Dailė': {'1-4': [('Spalvų maišymo laboratorija',
                    ('Iš raudonos ir geltonos spalvos sukuria oranžinę ir parenka ją iš trijų atspalvių.',
                     'Pagal dviejų dažų dėmelių pavyzdį atspėja, kokia spalva susidarys sumaišius.',
                     'Iš paveikslėlio suranda dvi vietas, kuriose panaudota ta pati šilta spalva.')),
                   ('Formų miestas',
                    ('Iš trijų trikampių ir dviejų stačiakampių sudėlioja namų eilę.',
                     'Paveikslėlyje randa keturias geometrines formas ir jas pažymi.',
                     'Sukuria naują namą pakeisdamas vieną stogo formą ir palygina siluetus.'))],
           '5-8': [('Perspektyvos paslaptys',
                    ('Dviejų kelių piešiniuose pažymi, kur susikerta tolstančios linijos.',
                     'Pataiso miesto gatvės eskizą, kuriame langai tolumoje nupiešti didesni.',
                     'Pagal horizonto liniją nupiešia trijų objektų išdėstymą iš arčiau į toliau.')),
                   ('Kompozicijos pusiausvyra',
                    ('Iš keturių formų sukuria asimetrinę, bet subalansuotą kompoziciją.',
                     'Palygina du plakatus ir nurodo, kur akį pirmiausia traukia kontrastas.',
                     'Vieną elementą perkėlęs į kitą pusę paaiškina, kaip keičiasi vaizdo pusiausvyra.'))],
           '9-12': [('Vizualinės žinutės analizė',
                     ('Palygina du socialinius plakatus ir nustato, kuriame vaizdas geriau perteikia žinutę.',
                      'Iš trijų spalvų derinių parenka tinkamiausią skubiam perspėjimui.',
                      'Sukuria plakato eskizą, kuriame vizualinė hierarchija matoma be papildomo teksto.')),
                    ('Meninių interpretacijų palyginimas',
                     ('Dviejų paveikslų reprodukcijose pažymi kompozicijos ir šviesos skirtumus.',
                      'Pagal pateiktą kontekstą iškelia dvi galimas kūrinio reikšmes.',
                      'Palygina, kaip pasikeičia prasmė pakeitus vieną simbolį savo kūrinyje.'))]},
 'Ekonomika ir verslumas': {'9-12': [('Asmeninio biudžeto planas',
                                      ('Iš 300 € mėnesio pajamų paskirsto 180 € būtinosioms išlaidoms ir '
                                       'apskaičiuoja likutį.',
                                       'Pagal trijų pirkinių kainas sudaro taupymo planą.',
                                       'Iš pateikto biudžeto suranda išlaidą, kuri viršija numatytą ribą.')),
                                     ('Verslo kainodara',
                                      ('Gaminio savikaina 8 €, pardavimo kaina 12 €: apskaičiuoja 4 € '
                                       'bendrąjį skirtumą.',
                                       'Pagal dviejų produktų pardavimų lentelę palygina bendrąjį pelną '
                                       'prieš kitas sąnaudas.',
                                       'Iš trijų kainodaros sprendimų parenka, kuris padengtų nurodytas '
                                       'sąnaudas.'))]},
 'Etika': {'1-4': [('Draugystės pasirinkimai',
                    ('Kai draugas pameta pieštuką, iš trijų reakcijų pasirenka pagalbos veiksmą.',
                     'Paveikslėlyje atpažįsta, kada reikia atsiklausti prieš paimant žaislą.',
                     'Iš dviejų dialogų parenka mandagų atsiprašymą.')),
                   ('Teisinga ar neteisinga?',
                    ('Pagal situaciją, kur vienas vaikas gauna visas priemones, pasiūlo teisingesnį '
                     'paskirstymą.',
                     'Iš trijų veiksmų atskiria pažado laikymąsi nuo sulaužymo.',
                     'Sudėlioja konfliktą sprendžiančių veiksmų seką.'))],
           '5-8': [('Asmeninės ribos',
                    ('Iš situacijų „apkabina be leidimo“ ir „pirmiausia paklausia“ atskiria pagarbų elgesį.',
                     'Pagal susirašinėjimo pavyzdį nusprendžia, kaip mandagiai atsisakyti.',
                     'Iš trijų patarimų parenka tinkamiausią, kai draugas spaudžia pasidalyti '
                     'slaptažodžiu.')),
                   ('Moralinės dilemos',
                    ('Pagal rastos piniginės istoriją sudėlioja tris galimus veiksmus ir pasekmes.',
                     'Palygina, kuo skiriasi sąžiningumas ir lojalumas, kai draugas nusirašinėja.',
                     'Iš situacijos atskiria faktą nuo asmeninio vertinimo.'))],
           '9-12': [('Etinių argumentų vertinimas',
                     ('Palygina du argumentus apie asmens duomenų viešinimą ir nustato, kuri teisė svarbi.',
                      'Pagal dilemą apie dirbtinį intelektą sudaro naudos ir žalos lentelę.',
                      'Atpažįsta klaidingą argumentą, kuris remiasi vien daugumos nuomone.')),
                    ('Atsakomybė ir pasirinkimai',
                     ('Iš trijų sprendimo variantų parenka tą, kuris gerbia kitų autonomiją.',
                      'Pagal pateiktą situaciją atskiria teisinę ir moralinę atsakomybę.',
                      'Sukuria sprendimo kriterijus situacijai, kur susikerta privatumas ir saugumas.'))]},
 'Filosofija': {'11-12': [('Argumento struktūra',
                           ('Iš pateiktų sakinių atskiria prielaidą ir išvadą.',
                            'Randa loginę klaidą teiginyje „visi taip mano, vadinasi, tiesa“.',
                            'Sukuria kontrargumentą teiginiui apie laisvę ir atsakomybę.')),
                          ('Minties eksperimentas',
                           ('Pagal hipotetinę dilemą išskiria dvi konkuruojančias vertybes.',
                            'Palygina dvi sprendimo taisykles pagal jų pasekmes.',
                            'Iš trijų argumentų pasirenka nuosekliausią, aiškiai nurodydamas prielaidas.'))]},
 'Fizika': {'7-8': [('Jėgos ir judėjimas',
                     ('Pagal dvi priešingas 5 N ir 3 N jėgas nustato atstojamąją 2 N.',
                      'Iš greičio ir laiko grafiko apskaičiuoja nueitą kelią.',
                      'Palygina judėjimą pastoviu ir kintamu greičiu pagal dvi schemas.')),
                    ('Elektros grandinė',
                     ('Iš baterijos, jungiklio ir lemputės sudėlioja uždarą grandinę.',
                      'Randa schemą, kurioje lemputė nedegs dėl atviro jungiklio.',
                      'Palygina nuoseklų ir lygiagretų dviejų lempučių jungimą.'))],
            '9-12': [('Judėjimo grafikai',
                      ('Pagal v(t) grafiką nustato pagreitį per pirmas 5 sekundes.',
                       'Palygina du kūnus, kurių greičiai 4 m/s ir 6 m/s, po 10 s.',
                       'Randa klaidą sprendime, kuriame supainioti kelio ir greičio vienetai.')),
                     ('Energijos tvermė',
                      ('Nuo 2 m aukščio krintančio kūno energijos diagramoje pažymi virsmus.',
                       'Pagal pateiktus duomenis apskaičiuoja potencinę energiją mgh.',
                       'Palygina energijos nuostolius dviejose schemose su trintimi ir be jos.'))]},
 'Fizinis ugdymas': {'1-4': [('Judėjimo kryptys',
                              ('Pagal rodykles atlieka seką „du žingsniai pirmyn–posūkis–vienas atgal“.',
                               'Iš trijų kliūčių trasų parenka tą, kurioje reikia šokti per žemą liniją.',
                               'Sudėlioja keturių judesių apšilimo korteles tinkama tvarka.')),
                             ('Pusiausvyros stotelės',
                              ('Iš trijų paveikslėlių atpažįsta stovėjimą ant vienos kojos.',
                               'Palygina, kur lengviau išlaikyti pusiausvyrą: rankos ištiestos ar prie šonų.',
                               'Sukuria saugią trijų pusiausvyros veiksmų seką ant grindų.'))],
                     '5-8': [('Judesių technikos analizė',
                              ('Pagal šuolio į tolį kadrus pažymi atsispyrimo ir nusileidimo momentus.',
                               'Iš trijų bėgimo laikysenų pasirenka taisyklingiausią.',
                               'Sulygina du apšilimo planus ir randa, kuriame praleistas sąnarių '
                               'paruošimas.')),
                             ('Komandinių žaidimų taktika',
                              ('Pagal 3 prieš 2 žaidėjų schemą pasirenka laisvą perdavimo kryptį.',
                               'Paveikslėlyje pažymi du komandos draugus, kuriuos dengia varžovai.',
                               'Palygina dvi gynybos schemas ir nustato neuždengtą zoną.'))],
                     '9-12': [('Krūvio planavimas',
                               ('Pagal pulsą prieš krūvį ir po jo sudaro atsistatymo grafiką.',
                                'Palygina dvi treniruočių savaites ir suranda per mažai poilsio turinčią.',
                                'Pagal pateiktus tikslus sudėlioja apšilimo, pagrindinės dalies ir atvėsimo '
                                'planą.')),
                              ('Sporto taktikos vertinimas',
                               ('Pagal rungtynių situacijos schemą parenka saugų perdavimo sprendimą.',
                                'Iš keturių epizodų nustato, kuriuose pažeista žaidimo taisyklė.',
                                'Sukuria trijų veiksmų komandos susitarimą prieš rungtynes.'))]},
 'Gamtos mokslai': {'1-4': [('Augalų augimo sąlygos',
                             ('Iš trijų vazonų paveikslėlių parenka augalą, kuriam trūksta šviesos.',
                              'Sudaręs bandymo seką atskiria laistomą ir nelaistomą sėklą.',
                              'Pagal savaitės nuotraukas surikiuoja sėklos dygimo etapus.')),
                            ('Medžiagų tyrinėjimas',
                             ('Iš trijų daiktų parenka tą, kuris traukia magnetą.',
                              'Pagal vandens bandymą suskirsto akmenį, kamštį ir šaukštą į plaukiančius ir '
                              'skęstančius.',
                              'Iš dviejų medžiagų atpažįsta skaidrią ir neskaidrią.'))],
                    '5-8': [('Medžiagų mišinių atskyrimas',
                             ('Pagal smėlio ir vandens mišinį parenka filtravimo būdą.',
                              'Iš trijų metodų parenka tinkamą druskai atskirti nuo vandens.',
                              'Sudėlioja filtravimo bandymo veiksmus teisinga seka.')),
                            ('Energijos virsmai',
                             ('Pagal žibintuvėlio schemą susieja cheminę, elektrinę ir šviesos energiją.',
                              'Iš trijų prietaisų parenka, kuris elektrą paverčia šiluma.',
                              'Randa klaidą schemoje, kur baterija pavaizduota kaip šviesos šaltinis.'))],
                    '9-12': [('Tyrimo duomenų patikimumas',
                              ('Pagal trijų matavimų lentelę apskaičiuoja vidurkį ir pastebi išskirtį.',
                               'Palygina bandymą su kontroliniu mėginiu ir be jo.',
                               'Iš grafiko atskiria koreliaciją nuo neįrodyto priežastingumo.')),
                             ('Ekosistemų sąveikos',
                              ('Iš mitybos tinklo pašalina vieną rūšį ir numato dvi pasekmes.',
                               'Pagal rūšių gausos diagramą nustato pokytį per penkerius metus.',
                               'Palygina du buveinių atkūrimo sprendimus pagal pateiktus rodiklius.'))]},
 'Gyvenimo įgūdžiai': {'5-8': [('Konflikto sprendimo dialogas',
                                ('Iš trijų reakcijų parenka tinkamą, kai draugas paėmė daiktą neatsiklausęs.',
                                 'Sudėlioja „įvardiju jausmą–prašau–susitariame“ pokalbio seką.',
                                 'Pataiso kaltinantį sakinį „Tu visada...“ į „Aš jaučiuosi..., kai...“.')),
                               ('Pagalbos prašymo situacijos',
                                ('Pagal patyčių situaciją parenka patikimą suaugusįjį, į kurį kreiptis.',
                                 'Iš trijų žinučių atpažįsta aiškų pagalbos prašymą.',
                                 'Sudaro veiksmų planą, jei grupėje dalijamasi nemalonia nuotrauka.'))],
                       '9-12': [('Sprendimų pasekmės',
                                 ('Pagal situaciją apie spaudimą dalyvauti rizikingoje veikloje įvardija dvi '
                                  'alternatyvas.',
                                  'Iš sprendimų medžio pasirenka saugiausią šaką.',
                                  'Palygina trumpalaikes ir ilgalaikes trijų pasirinkimų pasekmes.')),
                                ('Asmeninių ribų komunikacija',
                                 ('Pagal susirašinėjimą parengia aiškų atsisakymą neįžeisdamas kito.',
                                  'Iš trijų situacijų nustato, kada reikalingas aiškus sutikimas.',
                                  'Palygina pagarbią ir manipuliatyvią prašymo formuluotę.'))]},
 'Informatika': {'5-8': [('Algoritmų klaidų paieška',
                          ('Iš pateikto ciklo pašalina nereikalingą ketvirtą žingsnį, kad robotas pasiektų '
                           'tikslą.',
                           'Pagal pseudokodą nustato, kiek kartų kartojamas veiksmas, kai n = 5.',
                           'Iš dviejų sąlygų parenka tą, kuri teisingai tikrina, ar skaičius lyginis.')),
                         ('Duomenų vizualizavimas',
                          ('Iš 10 mokinių apklausos sudaro stulpelinę diagramą.',
                           'Pagal dvi diagramas nustato, kurioje klaidina pakeista ašies pradžia.',
                           'Palygina lentelės ir diagramos galimybes perteikti tuos pačius duomenis.'))],
                 '9-12': [('Programos testavimo atvejai',
                           ('Funkcijai, kuri priima amžių nuo 0 iki 120, sudaro tris ribinių reikšmių '
                            'testus.',
                            'Iš pseudokodo randa klaidą, dėl kurios ciklas nesibaigia.',
                            'Palygina dviejų algoritmų veiksmų skaičių, kai duomenų kiekis padvigubėja.')),
                          ('Duomenų sauga ir privatumas',
                           ('Pagal išgalvotą duomenų bazę nustato, kuriuos laukus reikia anonimizuoti.',
                            'Iš trijų slaptažodžių parenka atspariausią ir paaiškina požymius.',
                            'Pagal prieigos teisių lentelę randa vartotoją su pertekliniais leidimais.'))]},
 'Informatika (integruota)': {'1-4': [('Roboto kelio algoritmas',
                                       ('Pagal rodykles „pirmyn–pirmyn–dešinėn“ nuveda robotą iki medžio.',
                                        'Iš keturių rodyklių pašalina tą, dėl kurios robotas atsitrenkia į '
                                        'sieną.',
                                        'Sukuria trijų žingsnių kelią nuo namo iki mokyklos.')),
                                      ('Skaitmeniniai paveikslėliai',
                                       ('Iš 5×5 langelių tinklelio nuspalvina pateiktą pikselių širdelę.',
                                        'Pakeičia vieno langelio spalvą ir parodo, kuo pasikeitė piešinys.',
                                        'Pagal kodą „R–R–M–M“ nuspalvina keturis langelius dviem '
                                        'spalvomis.'))]},
 'Istorija': {'5-8': [('Istorijos laiko juosta',
                       ('Į laiko juostą įkelia 1009 m. ir 1253 m. datas tinkama seka.',
                        'Iš trijų šaltinių atskiria rašytinį, vaizdinį ir daiktinį.',
                        'Pagal šimtmečio taisyklę nustato, kuriam amžiui priklauso 1387 m.')),
                      ('Viduramžių miestai',
                       ('Pagal miesto planą pažymi turgaus aikštę, sieną ir vartus.',
                        'Iš trijų profesijų kortelių parenka viduramžių amatininką.',
                        'Palygina pilies ir miesto funkcijas pagal du aprašus.'))],
              '9-12': [('Istorinių šaltinių kritika',
                        ('Palygina du to paties įvykio liudijimus ir pažymi jų skirtumus.',
                         'Pagal šaltinio antraštę, datą ir autorių įvertina galimą šališkumą.',
                         'Atskiria pirminį šaltinį nuo vėliau parašyto istoriko komentaro.')),
                       ('XX amžiaus įvykių priežastys',
                        ('Iš keturių įvykių kortelių sudaro priežasties–pasekmės schemą.',
                         'Laiko juostoje surikiuoja tris pateiktus XX a. įvykius.',
                         'Palygina dvi interpretacijas, nurodydamas jas pagrindžiančius faktus.'))]},
 'Pilietiškumo pagrindai': {'9-12': [('Demokratinio sprendimo kelias',
                                      ('Pagal mokyklos tarybos situaciją sudėlioja pasiūlymo, diskusijos ir '
                                       'balsavimo etapus.',
                                       'Iš trijų teiginių atskiria piliečio teisę nuo pareigos.',
                                       'Pagal balsavimo rezultatus apskaičiuoja daugumos sprendimą.')),
                                     ('Informacijos patikimumas',
                                      ('Palygina dvi naujienas apie tą patį įvykį ir pažymi, kur nurodytas '
                                       'šaltinis.',
                                       'Iš pateiktų teiginių atskiria patikrinamą faktą nuo nuomonės.',
                                       'Sudaro trijų klausimų kontrolinį sąrašą prieš dalijantis žinute.'))]},
 'Psichologija': {'11-12': [('Atminties eksperimentas',
                             ('Pagal 10 žodžių sąrašą palygina iš karto ir po pertraukos prisimintus '
                              'žodžius.',
                              'Iš dviejų bandymų schemų atskiria kontrolinį ir eksperimentinį veiksnį.',
                              'Palygina duomenis, bet nedaro diagnozės apie dalyvį.')),
                            ('Socialinės įtakos situacijos',
                             ('Pagal grupės spaudimo situaciją atpažįsta konformizmo pavyzdį.',
                              'Palygina du sprendimus, kai žmogus renkasi vienas ir grupėje.',
                              'Iš trijų paaiškinimų atrenka tą, kuris remiasi pateiktu stebėjimu, o ne '
                              'stereotipu.'))]},
 'Technologijos': {'1-4': [('Medžiagų savybės',
                            ('Iš popieriaus, audinio ir medžio pavyzdžių atrenka lankstų ir standų daiktą.',
                             'Pagal tris paveikslėlius nustato, kuri medžiaga labiausiai tiktų skėčiui.',
                             'Iš keturių žingsnių sudėlioja saugią popierinės dėžutės gamybos seką.')),
                           ('Konstravimo iššūkis',
                            ('Iš šešių kaladėlių pastato tiltą, po kuriuo tilptų žaislinė mašina.',
                             'Palygina dvi konstrukcijas ir parenka stabilesnę pagal atramų vietą.',
                             'Iš trijų medžiagų pasirenka tinkamiausią lengvam vėjo malūnėliui.'))],
                   '5-8': [('Gaminio projektavimas',
                            ('Pagal tris reikalavimus sukuria telefono laikiklio eskizą su matmenimis.',
                             'Iš brėžinio suranda, kur konstrukcija per siaura 8 cm telefonui.',
                             'Palygina kartono ir faneros privalumus pasirinktam gaminiui.')),
                           ('Tvarus daiktų perdirbimas',
                            ('Iš panaudotos pakuotės suplanuoja pieštukinę ir pažymi būtinas dalis.',
                             'Palygina dviejų gaminių medžiagų sąnaudas ir atliekų kiekį.',
                             'Randa gamybos plano žingsnį, kuriame naudojamas nereikalingas vienkartinis '
                             'elementas.'))],
                   '9-12': [('Prototipo bandymas',
                             ('Pagal apkrovos matavimus nusprendžia, kurį iš trijų prototipų tobulinti.',
                              'Sudaro trijų bandymo kriterijų lentelę: tvirtumas, kaina, medžiagų kiekis.',
                              'Išbandymo ataskaitoje atskiria matavimo rezultatą nuo subjektyvaus '
                              'vertinimo.')),
                            ('Žiedinio dizaino sprendimai',
                             ('Iš gaminio gyvavimo ciklo schemos suranda daugiausia atliekų sukeliantį '
                              'etapą.',
                              'Palygina taisomo ir keičiamo gaminio sąnaudas per trejus metus.',
                              'Sukuria pakuotės dizainą, kurį būtų galima panaudoti antrą kartą.'))]},
 'Tikyba': {'1-4': [('Gerumo darbai',
                     ('Iš trijų situacijų parenka atjautos veiksmą sergančiam draugui.',
                      'Sujungia padėkos žodžius su tinkamomis kasdienėmis situacijomis.',
                      'Iš paveikslėlių sudėlioja pagalbos kitam istoriją.')),
                    ('Švenčių simboliai',
                     ('Prie Kalėdų ir Velykų iliustracijų priskiria tinkamus simbolius.',
                      'Iš trijų tradicijų atpažįsta bendruomenės susibūrimo pavyzdį.',
                      'Palygina du šventės vaizdus ir nurodo bendrą gerumo motyvą.'))],
            '5-8': [('Biblinio pasakojimo prasmė',
                     ('Pagal trumpą palyginimo ištrauką susieja veikėjų poelgius su pasekmėmis.',
                      'Iš trijų teiginių parenka tą, kuris atitinka perskaitytą tekstą.',
                      'Palygina dviejų veikėjų pasirinkimus, nurodo, kas juos skatina.')),
                    ('Tikėjimas ir bendruomenė',
                     ('Pagal bendruomenės pagalbos istoriją sudėlioja savanorystės veiksmų planą.',
                      'Iš pateiktų simbolių atpažįsta religinei tradicijai būdingus.',
                      'Palygina dvi pagalbos formas: asmeninę ir organizuotą.'))],
            '9-12': [('Religinio teksto interpretacija',
                      ('Pagal pateiktą ištrauką atskiria pažodinę ir simbolinę reikšmę.',
                       'Palygina dvi skirtingas teksto interpretacijas, remdamasis citatomis.',
                       'Sukuria diskusijos klausimus apie žmogaus atsakomybę kitam.')),
                     ('Religija ir visuomenė',
                      ('Pagal istorinį šaltinį įvardija religinės bendruomenės vaidmenį.',
                       'Palygina du etinio sprendimo pagrindimo būdus.',
                       'Pagal situaciją apie tarpreliginį dialogą parenka pagarbų atsakymą.'))]},
 'Visuomeninis ugdymas': {'1-4': [('Mano miesto paslaugos',
                                   ('Žemėlapyje sujungia biblioteką, ligoninę ir mokyklą su tinkamais '
                                    'simboliais.',
                                    'Pagal tris situacijas parenka, kur kreiptis pagalbos.',
                                    'Iš paveikslėlių sudėlioja saugų maršrutą į mokyklą.')),
                                  ('Laikas ir kalendorius',
                                   ('Iš trijų paveikslėlių nustato, kuris vaizduoja rudenį.',
                                    'Savaitės kalendoriuje pažymi, kuri diena eina po trečiadienio.',
                                    'Sudėlioja įvykius „rytas–popietė–vakaras“.'))]}}


def _band_for(grade: int, subject: str = "") -> str:
    if grade <= 4:
        return "1-4"
    if subject in {"Biologija", "Fizika", "Chemija"} and grade <= 8:
        return "7-8"
    if subject in {"Filosofija", "Psichologija"} and grade >= 11:
        return "11-12"
    if grade <= 8:
        return "5-8"
    return "9-12"


def _example_topics(level: str, subject: str, grade: int = 0, age: str = "") -> list[str]:
    """Show only ideas for which three concrete examples actually exist."""
    if level == "Ikimokyklinis ugdymas":
        areas = EARLY_AREAS[1:] if subject.startswith("Visos") else [subject]
        return [EARLY_CURATED[(age, a)][0] for a in areas if (age, a) in EARLY_CURATED]
    if level == "Priešmokyklinis ugdymas":
        areas = PRE_AREAS[1:] if subject.startswith("Visos") else [subject]
        return [PRE_CURATED[a][0] for a in areas if a in PRE_CURATED]
    if subject == "Visi dalykai":
        # Viena konkreti idėja iš skirtingų dalykų, o ne tuščias ekranas.
        choices = []
        for school_subject in subjects_for_grade(grade)[1:]:
            topics = _example_topics(level, school_subject, grade, age)
            if topics:
                choices.append(topics[0])
        return choices[:6]
    by_grade = GRADE_CURATED.get(subject, {}).get(grade, [])
    if by_grade:
        return [name for name, _ in by_grade]
    cards = OTHER_CURATED.get(subject, {}).get(_band_for(grade, subject), [])
    if not cards:
        return []
    # Gretimoms klasėms skirtingi iš anksto sukurti pavyzdžiai.
    chosen = cards[(grade - 1) % len(cards)]
    return [chosen[0]]


def _subject_for_topic(level: str, selected: str, topic: str, grade: int, age: str) -> str:
    """Resolve the real subject when the user selects 'all' instead of one area."""
    if not selected.startswith("Vis"):
        return selected
    if level == "Ikimokyklinis ugdymas":
        for area in EARLY_AREAS[1:]:
            record = EARLY_CURATED.get((age, area))
            if record and record[0] == topic:
                return area
    elif level == "Priešmokyklinis ugdymas":
        for area, record in PRE_CURATED.items():
            if record[0] == topic:
                return area
    else:
        for subject in subjects_for_grade(grade)[1:]:
            if topic in _example_topics(level, subject, grade, age):
                return subject
    return selected


def _read_data_file() -> list[dict]:
    if not DATA_FILE.is_file():
        return []
    try:
        return parse_plan(DATA_FILE.read_bytes())
    except (ValueError, OSError, UnicodeDecodeError):
        return []


def render_navigator(st, today: date, catalog_products=None):
    """V25 navigatorius: pagrindiniame ekrane tik pasirinkimas, temos ir kūrimo veiksmai."""
    st.markdown("### 🧭 Ugdymo temų navigatorius · V25.1")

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
                             f"v25_now_{grade}_{subject}_{r['order']}", catalog_products)
        with tab_next:
            if not future:
                st.caption("Artėjančių temų plane nėra.")
            for r in future:
                _render_idea(st, r["tema"], subject, level, grade, age, r["status"], source_url,
                             f"v25_next_{grade}_{subject}_{r['order']}", catalog_products)
        with tab_past:
            st.caption("Šios temos pagal planą jau nagrinėtos; naujų priemonių prioritetuose jų neberodome.")
            for r in past:
                st.markdown(f"✓ **{r['tema']}** · {r['start']:%m-%d}–{r['end']:%m-%d}")
            if not past:
                st.caption("Kol kas praėjusių temų nėra.")
    else:
        st.caption("Konkrečios redakcinės idėjos · tai ne patvirtintas savaitinis mokymo planas")
        topics = _example_topics(level, subject, grade_num, age)
        visible = [t for t in topics if "(patikrinti oficialų" not in t and
                   not t.startswith("Pasirinkite konkretų")]
        if visible:
            st.markdown("**Ką galima sukurti?**")
            for i, topic in enumerate(visible[:6], 1):
                actual_subject = _subject_for_topic(level, subject, topic, grade_num, age)
                actual_source = _source_choice(level, actual_subject)
                _render_idea(st, topic, actual_subject, level, grade, age,
                             "Idėja be patvirtintos dėstymo savaitės", actual_source,
                             f"v25_general_{grade or age}_{actual_subject}_{i}", catalog_products)
        else:
            st.info("Šiam pasirinkimui dar nėra konkrečiai parengtų užduočių. "
                    "Pasirinkite kitą dalyką arba peržiūrėkite oficialią programą nustatymuose.")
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
        examples = ideas_for(topic, subject, age, int(grade) if grade else 0, level)
        st.caption(subject + (f" · {grade} klasė" if grade else (f" · {age}" if age else "")))
        if examples:
            st.markdown("**3 konkrečios užduotys**")
            for i, ex in enumerate(examples, 1):
                st.write(f"{i}. {ex}")
        else:
            st.info("Šiai plano temai dar nėra individualiai parengtų užduočių. "
                    "Galite atsisiųsti ChatGPT užklausą, tačiau neišgalvojame pavyzdžių.")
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
