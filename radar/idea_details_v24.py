"""V24 – išsamios, kopijuojamos ugdymo priemonių idėjos.

Pagrįsta V23 data/ideas.json: jo neliečiame ir nedubliuojame.
Be DI/API; neskelbiame automatiškai sukurtų pavyzdžių kaip patikrintų faktų.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from typing import Iterable
from urllib.parse import urlparse

# Redakciškai parengti realių užduočių PAVYZDŽIAI; ne paklausos matavimai.
# Kiekvienas įrašas – skirtingos užduoties situacija su konkrečiu vaiko veiksmu.
EXAMPLES = {
    "kokią teisę": [
        "Austėja siūlo klasės išvykos vietą, bet kiti jos neišklauso. Vaikas pasirenka teisę išsakyti nuomonę ir būti išklausytam.",
        "Matas be leidimo atsiverčia sesės dienoraštį. Vaikas atpažįsta teisę į privatumą ir paaiškina, ko reikėtų paklausti.",
        "Pavargusiai Ievai visą vakarą neleidžiama žaisti ar ilsėtis. Vaikas susieja situaciją su teise į poilsį ir laisvalaikį.",
        "Naujokė į žaidimą nepriimama dėl kitokios kalbos. Vaikas įvardija teisę nebūti diskriminuojamam ir pasiūlo priėmimo veiksmą.",
        "Vaikas turi klausimą, tačiau jam neleidžiama gauti suprantamos informacijos. Vaikas suranda su informacija susijusią teisę.",
    ],
    "gerų darbų grandinė": [
        "Pastebėk vieną grupėje vieną žaidžiantį vaiką ir pakviesk prisijungti. Atlikus darbą pridedama grandinės juostelė.",
        "Pasisiūlyk padėti sudėti bendrus piešimo reikmenis. Vaikas paaiškina, kam ši pagalba buvo naudinga.",
        "Pasakyk draugui konkretų komplimentą apie jo pastangas, o ne išvaizdą. Pažymėk atliktą gerą darbą.",
        "Savarankiškai pastebėk, kam reikia pagalbos, ir pasiteirauk, ar gali padėti. Aptarkite, kodėl svarbu atsiklausti.",
        "Pasidalink bendru žaidimo įrankiu paeiliui. Pridėk grandinės dalį tik tada, kai iš tiesų pavyko susitarti.",
    ],
    "galiu pasakyti ne": [
        "Draugė nori apkabinti, tačiau vaikas nenori. Iš trijų vienodai pateiktų frazių pasirenkama „Ačiū, dabar nenoriu apsikabinti“.",
        "Bendraamžis nori pasiskolinti pieštukus neatsiklausęs. Vaikas pasirenka „Prašau pirma manęs paklausti“.",
        "Kitas vaikas atsisėda labai arti. Vaikas išbando sakinį „Man reikia daugiau vietos, prašau pasislinkti“.",
        "Draugas nori pakelti vaiką, kuriam baugu. Vaikas pasako „Nenoriu, prašau manęs nekelti“.",
        "Kažkas prašo parodyti asmeninę žinutę. Vaikas atpažįsta, kad gali atsisakyti, ir pasirenka pagarbų atsakymą.",
    ],
    "ką galėčiau pasakyti": [
        "Draugas be leidimo paima žaislą. Pasirink tinkamą frazę: „Prašau grąžinti, pirmiausia paklausk“.",
        "Kažkas kviečia žaisti pernelyg šiurkščiai. Vaikas pasirenka aiškų „Nenoriu taip žaisti“.",
        "Draugė norėtų apkabinti, o vaikas nenori. Vaikas atrenka pagarbų atsisakymą.",
        "Bendraamžis neklausia prieš fotografuodamas. Vaikas pasako, kad nesutinka būti fotografuojamas.",
        "Vaikas jaučia grėsmę, o kitas asmuo neklauso atsisakymo. Vaikas pasirenka, į kurį patikimą suaugusįjį kreipsis.",
    ],
    "rūšiuok dviem būdais": [
        "Duoti raudonas obuolys, žalias obuolys, raudonas puodelis ir žalias puodelis. Pirmiausia dėliojama pagal spalvą.",
        "Tie patys keturi daiktai perrūšiuojami pagal paskirtį: maistas ir indai. Vaikas įvardija naują taisyklę.",
        "Aštuoni drabužiai skirstomi į šiltus ir lengvus, o tada – į dėvimus ant kojų ir viršutinėje kūno dalyje.",
        "Šešios figūros pirma grupuojamos pagal spalvą, paskui – pagal kampų skaičių.",
        "Vaikas gauna jau surūšiuotą rinkinį ir išsiaiškina, pagal kurią iš dviejų galimų taisyklių jis sudėtas.",
    ],
    "surask bendrą požymį": [
        "Obuolys, kriaušė, slyva, šaukštas – atskirk daiktą, kuris nėra vaisius, ir paaiškink kodėl.",
        "Trikampis, kvadratas, stačiakampis, apskritimas – rask figūrą, kuri neturi kampų.",
        "Lietpaltis, skėtis, guminiai batai, akiniai nuo saulės – įvardyk, kuris daiktas skiriasi pagal paskirtį lietuje.",
        "Bitė, drugelis, boružė, katė – atrask, kuris gyvūnas nėra vabzdys, ir paaiškink požymį.",
        "Trys mediniai daiktai ir vienas metalinis – atrask skirtingą pagal medžiagą, ne spalvą.",
    ],
    "kas pasikeitė": [
        "Pirmame paveikslėlyje ant stalo yra obuolys, puodelis ir knyga, antrame knyga pakeista pieštuku. Vaikas įvardija pokytį.",
        "Pirmoje eilėje trys žali ir vienas geltonas lapas, kitoje vienas žalias lapas pakeistas geltonu. Vaikas suranda skirtumą.",
        "Figūrų eilėje mėlynas trikampis sukeistas vietomis su raudonu kvadratu. Vaikas pasako, kas pasikeitė.",
        "Virtuvės ir vonios daiktų grupėse dantų šepetėlis netikėtai atsiranda prie virtuvės daiktų. Vaikas pataiso grupavimą.",
        "Vaikas pats pakeičia vieną objekto požymį, o porininkas turi atrasti ir paaiškinti pasikeitimą.",
    ],
    "trupmen": [
        "Dvi vienodo dydžio picos: viena padalinta į 2 ir nuspalvinta 1 dalis, kita – į 4 ir nuspalvintos 3 dalys. Vaikas parenka didesnę trupmeną.",
        "Parodyta 1/2 ir 2/4 šokolado plytelės. Vaikas patikrina, kad kiekis vienodas, nors dalių skaičius skiriasi.",
        "Iš aštuonių vienodų obuolio skiltelių nuspalvintos trys. Vaikas įrašo 3/8 ir patikrina spalvindamas.",
        "Tame pačiame skritulyje pažymėta 1/4. Vaikas suranda antrą skritulį su 2/8 ir sujungia lygiavertes trupmenas.",
        "Pavaizduotos 3/6 ir 1/3 vienodo ilgio juostelės. Vaikas paaiškina, kodėl 3/6 yra didesnė dalis.",
    ],
    "laikro": [
        "Analoginis laikrodis rodo 7:30. Vaikas parenka skaitmeninį laiką ir patikrina valandinės rodyklės padėtį.",
        "Skaitmeninis laikas 14:15. Vaikas nustato rodykles analoginiame laikrodyje.",
        "Du laikrodžiai rodo 9:45 ir 10:15. Vaikas pasako, kuris laikas vėlesnis ir kiek minučių praėjo.",
        "Pamoka prasideda 8:00 ir trunka 45 minutes. Vaikas nustato pabaigos laiką.",
        "Rodyklės pastatytos taip, kad rodo 6:30, bet valandinė rodyklė palikta ties 6. Vaikas suranda ir pataiso klaidą.",
    ],
    "skaity": [
        "Vaikas perskaito „Padėk raudoną pieštuką prie knygos“ ir atlieka du nurodytus veiksmus.",
        "Vaikas perskaito „Katinas tupi po stalu“ ir pasirenka tą iš trijų vaizdų, kuris atitinka sakinį.",
        "Vaikas perskaito sakinį, kuriame sumaišyta žodžių tvarka, ir sudėlioja žodžius taisyklingai.",
        "Perskaitęs trumpą trijų sakinių istoriją vaikas suranda vieną detalę, kurios pasakojime nebuvo.",
        "Vaikas perskaito „Žiemą vaikai stato smėlio pilį“ ir pasako, ar tai tikėtina kasdienybėje, ar tiktų pasakai.",
    ],
    "s ir š": [
        "Iliustracijoje matoma šaka; vaikas pasirenka trūkstamą raidę _AKA iš S ir Š.",
        "Paveikslėlyje matomas sūris; vaikas užpildo žodį _ŪRIS reikiama raide.",
        "Vaikas girdi ar perskaito „šuo“ ir parenka paveikslėlį iš „šuo“ ir „sūris“.",
        "Vaikas gauna paveikslėlius šalikui, saulei, šukoms ir sėklai ir sugrupuoja juos pagal pirmą garsą.",
        "Žodyje „SALA“ tyčia parašyta „ŠALA“; vaikas atpažįsta, kaip raidės pakeitimas keičia reikšmę.",
    ],
}

# Kūrybinės kryptys specialiai skiriasi nuo bazinės mechanikos.
DIRECTIONS = {
    "kokią teisę": ["Situacijos pasekmių palyginimas: du skirtingi sprendimai ir jų rezultatai.", "Interaktyvi klasės teisių detektyvo istorija su keliomis susijusiomis scenomis."],
    "gerų darbų grandinė": ["Savaitės gerumo detektyvas: vaikas pastebi nematomą pagalbą, ne tik žymi darbus.", "Bendradarbiavimo misijų kalendorius su poriniais veiksmais."],
    "galiu pasakyti ne": ["Saugių dialogų konstruktorius: iš frazių dalių sudėk mandagų, bet aiškų atsisakymą.", "Situacijų teatrukas: keičiasi vaidmenys ir sprendimo pasekmės."],
    "trupmen": ["Trupmenų virtuvė: keisk recepto porcijas ir vizualiai palygink kiekius.", "Trupmenų klaidų detektyvas: surask neteisingai pažymėtą dalį."],
    "rūšiuok dviem būdais": ["Taisyklės spėjimas: vaikas pats sukuria grupavimo taisyklę, suaugęs ją atspėja.", "Persigrupuojantis sandėlis: tie patys objektai keliauja į naujas lentynas pagal kitą požymį."],
}



# Papildomi tiksliai įvardytų V23 idėjų pavyzdžiai. Ilgiausias raktažodis tikrinamas pirmas.
EXAMPLES.update({
    "teisė ar noras": [
        "Situacija: vaikas turi saugiai pasiekiamo geriamojo vandens. Pasirink „teisė / būtinas poreikis“ ir paaiškink, kodėl.",
        "Situacija: vaikas nori trečios tokios pačios žaislinės mašinos. Pasirink „noras“, ne būtina teisė.",
        "Situacija: vaikas mokosi ir gauna jo gebėjimams pritaikytą pagalbą. Pasirink su mokymusi susijusią teisę.",
        "Situacija: vaikas nori konkretaus mėlyno sąsiuvinio vietoj žalio. Atskirti pageidaujamą spalvą nuo teisės mokytis.",
        "Situacija: vaikas turi būti apsaugotas nuo smurto. Įvardyk, kodėl tai nėra pasirenkamas noras.",
    ],
    "24 prasmingų veiklų kalendorius": [
        "Gruodžio 1-oji: pasakyk ačiū žmogui ir įvardyk vieną konkretų jo padarytą darbą.",
        "Gruodžio 2-oji: kartu su draugu pasirūpinkite bendra knygų lentyna – tvarkingai grąžinkite skaitytas knygas.",
        "Gruodžio 3-ioji: perskaityk trumpą istoriją ir pasakyk, koks veikėjo elgesys buvo geranoriškas.",
        "Gruodžio 4-oji: nupiešk atviruką tam, kurį nori pradžiuginti, ir pasakyk, už ką esi jam dėkingas.",
        "Gruodžio 5-oji: kartu suplanuokite vieną mažą pagalbą grupėje, ją įvykdykite ir aptarkite rezultatą.",
    ],
    "advento skaitymo langeliai": [
        "Langelis 1: „Sniegas tyliai nuklojo kiemą.“ Vaikas pasirenka, ar istorija vyksta kieme, ar miške.",
        "Langelis 2: „Ugnė ant palangės padėjo raudoną žvaigždę.“ Vaikas randa, kokios spalvos daiktas minimas.",
        "Langelis 3: „Tomas padovanojo draugui savo piešinį.“ Vaikas pasako, ką dovanojo ir kam.",
        "Langelis 4: „Ryte ant takelio matėsi paukščio pėdutės.“ Vaikas pasirenka teisingą pėdsakų iliustraciją.",
        "Langelis 5: „Pirmiausia vaikai iškirpo snaigę, tada priklijavo ją ant lango.“ Vaikas sudėlioja dvi veiksmų iliustracijas teisinga seka.",
    ],
    "kuris vienetas tinka": [
        "Pieštuko ilgis apie 15. Vaikas parenka cm, ne m ar kg.",
        "Pieno pakelyje yra 1. Vaikas parenka l, ne mm ar g.",
        "Arbūzo masė apie 4. Vaikas parenka kg, ne ml ar cm.",
        "Skruzdėlės ilgis apie 5. Vaikas parenka mm ir trumpai paaiškina pasirinkimą.",
        "Stalo aukštis apie 75. Vaikas parenka cm ir atmeta 75 m.",
    ],
    "picos trupmenos": [
        "Apskrita pica padalyta į 4 lygias dalis, viena pažymėta. Vaikas parenka 1/4.",
        "Pica padalyta į 8 lygias dalis, 3 suvalgytos. Vaikas parodo 3/8 suvalgytos picos.",
        "Pavaizduotos dvi picos: 1/2 ir 2/4. Vaikas vizualiai patvirtina, kad dalys lygios.",
        "Ant tuščios į 6 dalis padalytos picos vaikas nuspalvina 5/6.",
        "Pica padalyta į nevienodas dalis. Vaikas paaiškina, kodėl vieno gabalėlio negalima automatiškai vadinti 1/4.",
    ],
    "trupmenų dvikova": [
        "1/2 prieš 3/4: vaikas pasirenka palyginti vienodo dydžio dalies modeliais ir užrašo 1/2 < 3/4.",
        "2/3 prieš 3/5: vaikas pasirenka bendrą vardiklį 15 ir užrašo 10/15 > 9/15.",
        "5/6 prieš 7/8: vaikas palygina atstumą nuo 1 ir nusprendžia, kad 7/8 didesnė.",
        "3/4 prieš 6/8: vaikas pastebi lygiavertes trupmenas ir pasirenka lygybės ženklą.",
        "4/5 prieš 5/6: vaikas pats nusprendžia, ar naudoti skaičių tiesę ar bendrą vardiklį, ir pagrindžia atsakymą.",
    ],
})
DIRECTIONS.update({
    "teisė ar noras": ["Poreikių detektyvas: nagrinėjama situacija, kurioje susiduria keli pageidavimai ir viena teisė."],
    "24 prasmingų veiklų kalendorius": ["Gerų darbų kelionė: kiekvienos dienos veiksmas vizualiai pakeičia bendrą klasės miestelį."],
    "picos trupmenos": ["Trupmenų virtuvė su kitais vienodo dydžio patiekalais ir pasirinkimų pasekmėmis."],
    "trupmenų dvikova": ["Strategijų laboratorija: dvi trupmenos, o vaikas pats renkasi palyginimo metodą."],
})


def _norm(text: str) -> str:
    return str(text or "").casefold().replace("š", "s").replace("ž", "z").replace("č", "c").replace("ė", "e").replace("ę", "e").replace("ą", "a").replace("į", "i").replace("ų", "u").replace("ū", "u")


def _curated(title: str, topic_name: str = "") -> tuple[list[str], list[str]]:
    t = _norm(title)
    for key in sorted(EXAMPLES, key=len, reverse=True):
        samples = EXAMPLES[key]
        if _norm(key) in t and (key != "kas pasikeitė" or _norm(topic_name) == _norm("Rūšiavimas pagal požymį")):
            return list(samples), DIRECTIONS.get(key, [])
    return [], []


def _grounded_snippets(description: str) -> list[str]:
    """Only split explicit source examples – no generic invented tasks."""
    desc = (description or "").strip()
    if ":" not in desc:
        return []
    after = desc.split(":", 1)[1].split(". ", 1)[0]
    chunks = [c.strip(" .;–") for c in re.split(r"[,;]", after) if len(c.strip()) >= 12]
    if len(chunks) < 2:
        return []
    return [c[0].upper() + c[1:] + "." for c in chunks[:5]]


def samples_for(idea, topic) -> tuple[list[str], list[str], bool]:
    samples, dirs = _curated(idea.title, topic.name)
    if samples:
        return samples, dirs, True
    return _grounded_snippets(idea.desc), [], False


def match_action(action, topics: Iterable):
    """Find exact idea associated with V23 action, avoiding title-only false matches."""
    for topic in topics:
        if topic.id != getattr(action, "topic_id", ""):
            continue
        for idea in topic.ideas:
            if idea.title == action.title:
                return topic, idea
    return None


def similar_products(topic, analysed: list, max_results: int = 4) -> list[dict]:
    """Match by V23's actual, grounded match records; never claim sales without CSV."""
    matches = []
    seen = set()
    for product, _analysis in analysed:
        if not any(getattr(tp, "id", None) == topic.id and strength >= 3 for tp, strength, _via in product.get("matches", [])):
            continue
        url = str(product.get("url") or "")
        if url in seen:
            continue
        seen.add(url)
        matches.append({"title": str(product.get("title") or "Produktas"), "url": url, "code": str(product.get("code") or "")})
        if len(matches) >= max_results:
            break
    return matches


def _valid_link(url: str) -> bool:
    try:
        p = urlparse(url)
        return p.scheme in ("https", "http") and bool(p.netloc)
    except ValueError:
        return False


def idea_prompt(topic, idea, examples: list[str], directions: list[str], fmt: str, scope: int = 30) -> str:
    src = "\n".join(f"{i}. {x}" for i, x in enumerate(examples, 1)) or "Pateiktame apraše nėra parengtų konkrečių situacijų – sukurk jas savarankiškai."
    alt = "\n".join(f"- {x}" for x in directions) or "Pasiūlyk bent 2 iš esmės kitokias mechanikas, ne vien kosmetinius pakeitimus."
    return f"""SUKURK IŠSAMŲ ORIGINALIOS UGDYMO PRIEMONĖS RINKINĮ PREKĖS ŽENKLUI „PROTUOLIUKAS“

Tema: {topic.name}
Darbinis produkto pavadinimas: {idea.title}
Tikslinė grupė: {topic.ages}
Ugdymo sritis: {topic.area}
Numatytas formatas: {fmt}
Ugdymo gebėjimas: {idea.skill}
Konkretus V23 idėjos aprašymas (PRIVALOMA juo remtis):
{idea.desc}

IDĖJOS PAGRINDU GRĮSTI PAVYZDŽIAI:
{src}

GALIMOS KITOKIOS MECHANIKOS:
{alt}

TAVO UŽDUOTIS:
1. Pirmiausia trumpai ir tiksliai paaiškink, ką kiekvienoje užduotyje mato ir daro vaikas, kokia teisingo atsakymo logika ir kaip tikrinama, ar ji vienareikšmė.
2. Sukurk {scope} pilnai užrašytų, įvairove pasižyminčių užduočių. Pateik ne temas ar bendrus šablonus, o VISĄ užduoties tekstą, objektus / situaciją, pasirinkimus (jei reikalingi) ir atsakymą. Nekartok užduočių.
3. Jei priemonė interaktyvi, kiekvienai mechanikai aprašyk realų vaiko veiksmą: paspaudimą, braukimą, tempimą, konstravimą, judėjimą ar stebimą pokytį. Nepaversk visų užduočių vien poravimu arba rūšiavimu.
4. Prireikus numatyk 2–3 sunkumo lygius, bet nekurk dirbtinio progreso, taškų ar laikmačių mažiems vaikams.
5. Pasiūlyk bent du kitokius, savarankiškus produkto variantus – jie turi skirtis ugdymo kampu / veiklos mechanika, ne vien iliustracijomis.
6. Pateik tikro produkto gamybos planą: reikalingi objektai / iliustracijos, užduočių skaičius, lapai arba ekranai, pagrindinės logikos taisyklės ir kokybės patikra.
7. Viską pateik taisyklinga lietuvių kalba, atsižvelgdamas į vaikų amžių ir individualius gebėjimus. Užduotys turi būti pedagogiškai tikslios, aiškios ir vienareikšmės.
8. Vizualui numatyk vientisas kokybiškas akvarelines (watercolor) iliustracijas šviesiame fone, be svetimų autorių kūrybos kopijavimo. Nenaudok svetimų tekstų / iliustracijų be teisių.
9. Jei formatas HTML: orientacija į vertikalų telefoną, patogios lietimo zonos, jokių garsų; žalia rodyklė „Kita užduotis“ tik atlikus teisingai. Jei PDF: aiškūs A4 lapai ir reali spausdinimo apimtis. Jei PPT: tikras interaktyvumas skaidrių demonstravimo režimu.
10. Nepalik vien antraščių ir idėjų – pateik pilną turinį, kurį būtų galima panaudoti ruošiant parduodamą rinkinį.

Svarbu: tai kūrybinis užsakymas, ne įrodymas, kad konkreti priemonė rinkoje paklausi. Jei kuri nors detalė iš idėjos neaiški, pasirink pedagogiškai pagrįstą sprendimą ir jį aiškiai įvardyk."""


def render_idea(st, topic, idea, analysed: list, today: date, key: str):
    """One expanded idea only: mobile-friendly and no duplicate widget IDs."""
    st.markdown(f"**{idea.title}**")
    st.caption(f"{topic.ages} · {topic.area} · {idea.skill}")
    st.markdown("**Kaip veikia priemonė?**")
    st.write(idea.desc)
    samples, directions, curated = samples_for(idea, topic)
    if samples:
        st.markdown("**Konkretūs užduočių pavyzdžiai**")
        if curated:
            st.caption("Redakciškai parengti pavyzdžiai, skirti idėjai išplėtoti.")
        else:
            st.caption("Apraše jau įvardytos konkrečios situacijos / objektai. Tai ne naujai sugeneruotos užduotys.")
        for i, sample in enumerate(samples, 1):
            st.markdown(f"{i}. {sample}")
    else:
        st.caption("Šiai idėjai V23 duomenyse atskirų parengtų situacijų nėra. Pilnas mechanikos aprašymas aukščiau perduodamas į ChatGPT užklausą, kuri prašo konkrečių užduočių, o ne bendrų idėjų.")
    if directions:
        st.markdown("**Kaip šią idėją paversti kitokiu produktu?**")
        for alt in directions:
            st.markdown(f"- {alt}")
    related = similar_products(topic, analysed)
    if related:
        st.markdown("**Panašūs produktai Jūsų kataloge**")
        st.caption("Teminis sutapimas pagal katalogo analizę – tai dar ne identiškas turinys ar pardavimo duomenys.")
        for p in related:
            label = (p["code"] + " · " if p["code"] else "") + p["title"]
            if _valid_link(p["url"]):
                st.markdown(f"- [{label}]({p['url']})")
            else:
                st.write("- " + label)
        st.info("Prieš kurdami naują rinkinį, palyginkite jo mechaniką su turimais. Gali labiau apsimokėti papildyti ar reklamuoti esamą priemonę.")
    choice_col, scope_col = st.columns(2)
    formats = list(dict.fromkeys(topic.formats + ["HTML", "PDF", "PowerPoint"]))
    selected_fmt = choice_col.selectbox("Rinkinio formatas", formats, key=key+"_fmt")
    scope = scope_col.selectbox("Užduočių apimtis", [20, 30, 40, 50], index=1, key=key+"_count")
    prompt = idea_prompt(topic, idea, samples, directions, selected_fmt, scope)
    st.markdown("**Paruošta užklausa ChatGPT**")
    st.caption("Tekstą nukopijuokite paspaudę kopijavimo piktogramą žemiau. Mokamos API nereikia.")
    st.code(prompt, language=None)
    st.download_button("Atsisiųsti užklausą TXT", data=prompt.encode("utf-8"),
                       file_name="protuoliukas_ideja_chatgpt.txt", mime="text/plain",
                       key=key+"_download")


def library_picker(st, topics: list, analysed: list, today: date):
    """Single chooser instead of hundreds of expanders / duplicate IDs."""
    choices = [(tp, idea) for tp in topics for idea in tp.ideas]
    if not choices:
        return
    labels = [f"{tp.name} · {idea.title}" for tp, idea in choices]
    with st.expander("🔎 Išsamiai peržiūrėti idėją ir paruošti ChatGPT", expanded=False):
        picked = st.selectbox("Pasirinkti konkrečią idėją", range(len(choices)),
                              format_func=lambda i: labels[i], key="v24_library_picker")
        tp, idea = choices[picked]
        digest = hashlib.sha1((tp.id + ":" + idea.title).encode("utf-8")).hexdigest()[:12]
        render_idea(st, tp, idea, analysed, today, key="v24_lib_"+digest)
