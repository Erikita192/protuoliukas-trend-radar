# Protuoliuko galimybių centras – V24 atnaujinimas V23 saugyklai

**SVARBU:** tai **saugus V23 atnaujinimo paketas**, o ne savarankiška visų V23 failų kopija. Jis skirtas esamai GitHub saugyklai `Erikita192/protuoliukas-trend-radar`, kur jau įdiegta V23, su visais jos `data/` failais ir katalogu. **Netrinkite kitų failų ir nekeiskite `data/` aplanko.**

## Įdiegimas per GitHub

1. Išarchyvuokite ZIP telefone ar kompiuteryje. Į esamos saugyklos **pagrindinį katalogą** įkelkite visus išarchyvuotus failus ir aplankus, palikdami jų struktūrą (`radar/`, `.github/workflows/`, `tests/`). Sutampančius failus iš šio paketo leiskite pakeisti. **Nešalinkite** likusių V23 failų.
2. GitHub saugykloje atsidarykite **Actions → Pritaikyti V24 galimybių centrui → Run workflow**, jei automatinis paleidimas po įkėlimo neprasidėjo. Įsitikinkite, kad veiksmas pažymėtas žalia varnele.
3. Automatinis veiksmas `upgrade_v24.py` patikrina, kad bazė tikrai yra V23, prideda dvi V24 vietas `streamlit_app.py`, patikrina sintaksę ir testus ir įrašo rezultatą kaip naują GitHub versiją. Streamlit Cloud paprastai paima naujausią `main` commit; prireikus paspauskite **Reboot** programėlės Streamlit Cloud valdymo skydelyje.
4. Po sėkmingo veiksmo atverkite to paties **Actions** paleidimo puslapį ir apačioje **Artifacts → protuoliukas_galimybiu_centras_v24**. Ten atsisiųsite **pilną V24 ZIP** (sudarytą iš realių GitHub V23 + V24 failų).
5. Jei GitHub Actions negali įrašyti commit, saugyklos **Settings → Actions → General → Workflow permissions** turi leisti **Read and write permissions**. Alternatyva – GitHub Codespaces terminale paleisti `python upgrade_v24.py`, tada įrašyti pakeistą `streamlit_app.py` į GitHub.

**Pastaba:** negalima siųsti ZIP failo tiesiai į GitHub kaip vieno failo – reikia įkelti jo turinį. Naujas `radar/idea_details_v24.py` pats neįsijungia, kol neįvykdomas `upgrade_v24.py`.

## Ką pakeičia V24

- Pagrindinės rekomendacijos išlieka trumpos, bet po kūrimo idėjomis atsiranda išsami „Konkrečios užduotys ir ChatGPT rinkinys“ dalis.
- Bibliotekoje virš senojo visų temų sąrašo atsiranda idėjos pasirinkimo laukas; visas 200 idėjų fondas nekeičiamas.
- Svarbioms idėjoms pridėti redakciškai parengti 5 skirtingi tikri užduočių pavyzdžiai, kelios alternatyvios mechanikos.
- Kiekvienai idėjai, net jei jai dar nesukurta atskirų redakcinių pavyzdžių, galima kopijuoti išsamų **30 užduočių rinkinio užsakymą ChatGPT** pagal jos originalų V23 detalų aprašymą; pasirenkamas formatas ir 20/30/40/50 užduočių.
- Parodomi tik tie panašūs parduotuvės produktai, kuriuos V23 katalogo atitikimo logika iš tiesų susiejo su tema; tai ne pardavimo ar paklausos įrodymas.
- Nepakeičiami: katalogo nuskaitymas, duomenų importai, visas kalendorius, Idėjos transformatorius, V23 duomenų failai, originalus logotipas.

## Šio leidimo ribos

V24 **dar neapima 3–5 rankiniu būdu patikrintų naujų pavyzdžių visoms 200 idėjų**: kur pavyzdžių dar nėra, to neslepiame – naudojame originalų detalų V23 aprašą ir detalų ChatGPT užklausos tekstą. Tai sąmoninga apsauga nuo vienodų, išgalvotų užduočių. Tolesnėje versijoje pildyti konkrečius redakcinius pavyzdžius atskirai.

ZIP buvo parengtas remiantis viešai matomu V23 `streamlit_app.py`, `radar/opportunities.py`, `radar/topics.py`, `radar/ui.py` bei `data/ideas.json` kodu GitHub; **nebuvo atsisiųstas originalus visas V23 archyvas**. Todėl šis atnaujinimas patikimai nepretenduoja būti pilnu nepriklausomu V23/V24 sistemos atsarginiu archyvu.

### Patikros

V24 priedo lokalūs 7 testai praėjo (turinio pavyzdžių parinkimas, tikslus susiejimas su V23 idėja, sąsaja su katalogu, migracijos idempotentiškumas ir nesuderintos bazės atmetimas). Automatinis GitHub veiksmas papildomai tikrina tikslų V23 programos AST ir kompiliuoja `streamlit_app.py`. **Visos realios Streamlit Cloud UI veiksenos ir visas senasis V23 testų rinkinys dar nepatikrinti.**
