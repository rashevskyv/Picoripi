"""A family sync rewrites the other project's files, so that project's saved session must not stay."""
import pickle

from plugins.zelda_ww import family


def test_the_session_is_moved_aside_unless_it_has_unsaved_edits(tmp_path):
    (tmp_path / ".picoripi_session").write_bytes(pickle.dumps({"edited_data": {}}))
    (tmp_path / ".picoripi_session.json").write_text('{"edited_data": {}}', encoding="utf-8")

    assert family._forget_session(tmp_path) is None

    assert sorted(path.name for path in tmp_path.iterdir()) == [
        ".picoripi_session.before_sync.bak", ".picoripi_session.json.before_sync.bak"]

    (tmp_path / ".picoripi_session.json").write_text('{"edited_data": {"0,1": "new"}}', encoding="utf-8")

    assert "unsaved edits" in family._forget_session(tmp_path)
    assert (tmp_path / ".picoripi_session.json").is_file()
