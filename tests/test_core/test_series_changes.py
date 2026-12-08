from core.glossary.series_changes import mark_reviewed, pending_changes, record_change


def test_other_project_sees_merged_edits_once(tmp_path):
    path = tmp_path / "_glossary" / "glossary.json"
    path.parent.mkdir()
    record_change(path, "Link", "Лінк", "Лінкі", "gameA")
    record_change(path, "Link", "Лінкі", "Лінка", "gameA")
    record_change(path, "Epona", "Епона", "Епона", "gameA")
    assert pending_changes(path, "gameA") == []
    assert pending_changes(path, "gameB") == [("Link", "Лінк", "Лінка")]
    mark_reviewed(path, "gameB")
    assert pending_changes(path, "gameB") == []


def test_term_games_marks_unreviewed_games(tmp_path):
    from core.glossary.series_changes import record_uses, term_games
    path = tmp_path / "glossary.json"
    record_uses(path, "A", "TP", {"Gohma": 3, "Link": 0})
    record_uses(path, "B", "WW", {"Gohma": 2})
    record_change(path, "Gohma", "Гохма", "Ґохма", "A")
    assert sorted(term_games(path)["Gohma"]) == [("TP", 3, False), ("WW", 2, True)]
    assert "Link" not in term_games(path)
