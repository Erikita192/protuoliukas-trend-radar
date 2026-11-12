"""Dependency-free regression tests for the V24 add-on."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from radar.idea_details_v24 import samples_for, idea_prompt, match_action, similar_products
from upgrade_v24 import upgrade_text


class DetailsTests(unittest.TestCase):
    def topic(self, name="Vaiko teisės"):
        idea = NS(title="Kokia teisė čia svarbi?", desc="Vaikas analizuoja kasdienes situacijas ir parenka teisę.", skill="teisių pažinimas", effort="V")
        return NS(id="vaiko-teises", name=name, area="Socialinis emocinis", ages="6–9 m.", formats=["PowerPoint", "PDF"], ideas=[idea])

    def test_matching_action(self):
        topic = self.topic()
        action = NS(topic_id="vaiko-teises", title="Kokia teisė čia svarbi?")
        self.assertEqual(match_action(action, [topic]), (topic, topic.ideas[0]))
        self.assertIsNone(match_action(NS(topic_id="other", title=action.title), [topic]))

    def test_rights_examples_are_specific(self):
        tp = self.topic()
        samples, alternatives, editorial = samples_for(tp.ideas[0], tp)
        self.assertGreaterEqual(len(samples), 5)
        self.assertTrue(editorial)
        self.assertIn("dienoraštį", " ".join(samples))
        self.assertTrue(alternatives)

    def test_christmas_examples_are_specific(self):
        tp = self.topic(name="Adventas")
        tp.ideas = [NS(title="Gerų darbų grandinė", desc="Klasė prideda grandinės dalis.", skill="bendradarbiavimas", effort="G")]
        items, _alts, flag = samples_for(tp.ideas[0], tp)
        self.assertTrue(flag)
        self.assertEqual(len(items), 5)
        self.assertIn("grand", " ".join(items).lower())

    def test_unknown_idea_does_not_invent_examples(self):
        tp = self.topic(name="Speciali nauja tema")
        idea = NS(title="Nežinoma savita mechanika", desc="Tyrinėja struktūrą.", skill="tyrinėjimas", effort="G")
        items, directions, editorial = samples_for(idea, tp)
        self.assertEqual(items, [])
        self.assertFalse(editorial)
        self.assertEqual(directions, [])
        prompt = idea_prompt(tp, idea, items, directions, "PDF", 30)
        self.assertIn("30 pilnai", prompt)
        self.assertIn("Tyrinėja struktūrą.", prompt)
        self.assertIn("original", prompt.lower())

    def test_overlap_is_not_sales_claim(self):
        tp = self.topic()
        another = self.topic(name="Another"); another.id = "another"
        prod = {"title": "Vaikų teisės", "url": "https://example.com/a", "matches": [(tp, 3, "keywords"), (another, 1, "keywords")]}
        results = similar_products(tp, [(prod, {})])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Vaikų teisės")


class UpgradeTests(unittest.TestCase):
    def sample_v23(self):
        return '''"""PROTUOLIUKO GALIMYBIŲ CENTRAS V23"""
from radar import transformer as tr
st.set_page_config(page_title="Protuoliuko galimybių centras · V23")
def show_actions(actions, empty_msg, max_items=4):
    for a in actions[:max_items]:
        render(st, action_html(a))
with TABS[2]:
    st.markdown(f"**Rasta {len(picked_topics)} temų ir {n_ideas} konkrečių idėjų.**")
"GALIMYBIŲ CENTRAS · V23"
'''

    def test_upgrader_once_and_idempotent(self):
        text = self.sample_v23()
        out = upgrade_text(text)
        self.assertIn("id24.library_picker", out)
        self.assertIn("id24.render_idea", out)
        self.assertIn("GALIMYBIŲ CENTRAS · V24", out)
        self.assertEqual(upgrade_text(out), out)

    def test_unsupported_baseline_fails_without_changes(self):
        with self.assertRaises(RuntimeError):
            upgrade_text('print("not V23")')


if __name__ == "__main__":
    unittest.main()
