"""core/reflow.py: better line breaks with the same words, tags and pages; the plugins' re-wrap rules."""
import re

from core.reflow import Box, reflow_text
from plugins.base_game_rules import BaseGameRules
from plugins.zelda_bmg.rules import GameRules as TwilightPrincessRules
from plugins.zelda_ww.reflow import rules_for

TAGS = re.compile(r"\{[^}]*\}|\[[^\]]*\]")


def _box(width, maximum=None):
    """A window measured in visible characters."""
    return Box(lambda line: len(TAGS.sub("", line)), width, maximum or width)


def _reflow(text, width, source="", lines_per_page=4, **rules):
    return reflow_text(text, source, lines_per_page, [_box(width)], rules)


def test_a_page_with_a_hanging_word_and_a_lone_word_is_re_broken():
    new, pages = _reflow("Ми рушаємо на\nсам\nпівніч.", 30)

    assert new == "Ми рушаємо на сам північ."
    assert pages[0]["lines"] == [3, 1]


def test_a_line_wider_than_its_window_takes_a_free_line_of_the_page():
    new, pages = _reflow("Цей дуже довгий рядок ніяк не влазить у вікно.", 30, grow=True)

    assert all(len(line) <= 30 for line in new.split("\n"))
    assert " ".join(new.split()) == "Цей дуже довгий рядок ніяк не влазить у вікно."
    assert pages[0]["why"] == ["too wide"] and "too_wide" not in pages[0]


def test_a_line_that_cannot_be_broken_is_reported():
    new, pages = _reflow("Нікчеменепрохідноземельність!", 10)

    assert new == "Нікчеменепрохідноземельність!"
    assert pages == [{"page": 1, "too_wide": 19, "kept": "no break fits"}]


def test_a_name_in_capitals_keeps_with_its_noun():
    new, _ = _reflow("Увімкнено захист на карті SD.", 20)

    assert any("карті SD" in line for line in new.split("\n"))


def test_the_next_page_starts_where_it_did():
    text = "Ми рушаємо на\nсам\nпівніч.\nХутко!\nДруга сторінка."

    new, _ = _reflow(text, 30, lines_per_page=4)

    assert new.split("\n")[4] == "Друга сторінка."


def test_a_game_box_is_a_page_and_gets_no_padding():
    text = "Ми рушаємо на\nсам\nпівніч.{box}\n\nДруга скринька."

    new, _ = _reflow(text, 30, page_break=r"\{box\}")

    assert new == "Ми рушаємо на сам північ.{box}\n\nДруга скринька."


def test_a_tag_that_opens_every_line_goes_on_the_new_lines():
    new, _ = _reflow("{c}Ми рушаємо на\n{c}сам\n{c}північ.", 30, line_prefix=r"\{c\}")
    mixed = "{c}Ми рушаємо на\nсам\nпівніч."

    assert new == "{c}Ми рушаємо на сам північ."
    assert _reflow(mixed, 30, line_prefix=r"\{c\}")[0] == mixed


def test_the_plugin_can_lay_out_narrower_than_the_window_accepts():
    text = "Один два три чотири п’ять шість сім вісім дев’ять десять."

    new, _ = _reflow(text, 40, grow=True, warn_width=25)

    assert len(new.split("\n")) == 3 and all(len(line) <= 25 for line in new.split("\n"))


def test_blank_line_pages_keep_their_separators():
    text = "Ми рушаємо на\nсам\nпівніч.\n\nДруга сторінка."

    new, _ = _reflow(text, 30, lines_per_page=None)

    assert new == "Ми рушаємо на сам північ.\n\nДруга сторінка."


def test_whole_sentences_are_not_merged_into_a_line_that_breaks_one():
    text = "Привіт, друже!\nЯк ти там у мандрах, тримаєшся?\nНе втомився?"

    assert _reflow(text, 36) == (text, [])
    assert _reflow(text, 60)[0] == "Привіт, друже! Як ти там у мандрах, тримаєшся? Не втомився?"


def test_a_fault_is_fixed_without_giving_up_the_break_after_a_sentence():
    text = "Збереження...\nНе торкайтеся карти пам’яті та\nкнопки живлення."

    new, _ = _reflow(text, 36)

    assert new == "Збереження...\nНе торкайтеся карти пам’яті\nта кнопки живлення."


def test_a_list_keeps_its_lines():
    text = "— Перший пункт\n— Другий пункт"

    new, pages = _reflow(text, 40)

    assert new == text and pages == [{"page": 1, "kept": "list or header"}]


def test_a_tag_or_a_name_in_the_original_does_not_make_a_header():
    text = "Ми рушаємо на\nсам\nпівніч."

    for source in ("Hold {A} to crouch\nand crawl.", "go to the Mother Isles\nIsland..."):
        assert _reflow(text, 30, source=source)[0] == "Ми рушаємо на сам північ."
    assert _reflow(text, 30, source="Sea Flower    20 Rupees\nIt smells.")[0] == text


def test_a_button_and_a_dash_stay_together_at_the_start_of_a_line():
    text = "Дістань бомбу: {A} — кинути,\n{R} — покласти під ноги."

    assert _reflow(text, 40) == (text, [])


def test_a_break_at_a_pause_stays_and_the_rest_is_re_broken():
    text = "Зачекай...{pause}\nМи рушаємо на\nсам\nпівніч."

    new, _ = _reflow(text, 30, hard_break=r"\{pause\}")

    assert new == "Зачекай...{pause}\nМи рушаємо на сам північ."


def test_joining_lines_adds_no_space_before_a_closing_tag_and_keeps_a_hyphenated_word():
    text = "Ти нікчемі-\nбатькові на\nсам{end} гідність."

    new, _ = _reflow(text, 60, glue_left=r"\{end\}")

    assert "нікчемі-батькові" in new and "сам{end}" in new


def test_a_second_pass_changes_nothing():
    once, _ = _reflow("Ми рушаємо на\nсам\nпівніч, а\nтам буде видно.", 20)

    assert _reflow(once, 20) == (once, [])


def test_a_plugin_that_describes_nothing_leaves_tagged_pages_alone():
    rules = BaseGameRules().get_reflow_rules(0, 0)

    text = "Ми рушаємо на\n{PLAYER}\nпівніч."
    assert reflow_text(text, "", 4, [_box(40)], rules)[0] == text
    assert reflow_text("Ми рушаємо на\nсам\nпівніч.", "", 4, [_box(40)], rules)[0] == "Ми рушаємо на сам північ."


def test_twilight_princess_skips_choices_and_values_and_measures_names_at_their_longest():
    rules = TwilightPrincessRules()

    assert rules._reflow_skip_page("Так?{escape:0:0008}") == "answer choices"
    assert rules._reflow_skip_page("Просто текст{escape:0:0000}") is None
    assert rules._widest_names("Гей, {escape:0:0000} та {F:Epona}!") == "Гей, Лінкольн та Лінкольн!"


def test_wind_waker_hd_re_wraps_talk_and_not_signs():
    talk = {"balloon": "Text", "character": "Aryll"}

    assert rules_for({"balloon": "Sign", "character": "Aryll"}) is None
    assert rules_for({"balloon": "Text", "character": "Letter"}) is None
    assert rules_for(talk)["skip_page"]("У тебе [RupeeCount] рупій") == "a value the game fills in"
    assert rules_for(talk)["skip_page"]("Це [Red]меч[/C]![Wait:10]") is None
    assert rules_for(talk)["measure_as"]("[Name]!") == "Лінкольн!"
