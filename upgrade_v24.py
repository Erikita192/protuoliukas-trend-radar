"""Apply V24 to an existing V23 GitHub working tree, without rewriting V23 data.

Usage: python upgrade_v24.py
Works idempotently; fails safely if baseline anchors are different.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "streamlit_app.py"
MODULE = ROOT / "radar" / "idea_details_v24.py"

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
    if "from radar import idea_details_v24 as id24" in source:
        if all(s in source for s in ("id24.render_idea", "id24.library_picker", "GALIMYBIŲ CENTRAS · V24")):
            return source  # safe repeated invocation
        raise RuntimeError("Rasti daliniai V24 pakeitimai – nenorime jų dubliuoti. Tikrinkite GitHub istoriją.")
    if "GALIMYBIŲ CENTRAS · V23" not in source:
        raise RuntimeError("Neaptiktas V23 antraštės žymuo. Versija nepakeista.")
    changes = [(IMPORT_OLD, IMPORT_NEW), (ACTION_OLD, ACTION_NEW), (LIB_OLD, LIB_NEW)]
    result = source
    for old, new in changes:
        count = result.count(old)
        if count != 1:
            raise RuntimeError(f"Reikalingas V23 kodo fragmentas rastas {count} kartus (tikėtasi 1): {old[:90]!r}. Failas nepakeistas.")
        result = result.replace(old, new, 1)
    result = result.replace("GALIMYBIŲ CENTRAS · V23", "GALIMYBIŲ CENTRAS · V24")
    result = result.replace('page_title="Protuoliuko galimybių centras · V23"',
                            'page_title="Protuoliuko galimybių centras · V24"')
    result = result.replace('"""PROTUOLIUKO GALIMYBIŲ CENTRAS V23',
                            '"""PROTUOLIUKO GALIMYBIŲ CENTRAS V24')
    ast.parse(result, filename=str(APP))
    return result


def main() -> None:
    if not APP.is_file():
        raise SystemExit("Trūksta streamlit_app.py – įkelkite šį paketą į ESAMOS V23 GitHub saugyklos šaknį.")
    if not MODULE.is_file():
        raise SystemExit("Trūksta radar/idea_details_v24.py – archyvo aplankų struktūra turi būti išsaugota.")
    source = APP.read_text(encoding="utf-8")
    updated = upgrade_text(source)
    if source == updated:
        print("V24 jau įdiegta; jokių dublikatų.")
        return
    # Write only after successful AST parse and all anchor checks.
    tmp = APP.with_name("streamlit_app.v24.tmp")
    tmp.write_text(updated, encoding="utf-8")
    tmp.replace(APP)
    print("V24 pritaikyta: V23 funkcijos išsaugotos, papildytos išsamios idėjos ir ChatGPT užklausos.")


if __name__ == "__main__":
    main()
