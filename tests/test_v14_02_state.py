"""v14_02_state 테스트: seen/pending 저장과 확정."""
import json

import v14_02_state as st


def notice(pan_id):
    return {"PAN_ID": pan_id, "PAN_NM": f"공고 {pan_id}"}


def test_load_seen_missing_file_is_first_run(tmp_path):
    seen, first_run = st.load_seen(tmp_path)
    assert seen == set()
    assert first_run is True


def test_load_seen_existing_file_is_not_first_run(tmp_path):
    (tmp_path / "seen.json").write_text(json.dumps(["A", "B"]), encoding="utf-8")
    seen, first_run = st.load_seen(tmp_path)
    assert seen == {"A", "B"}
    assert first_run is False


def test_load_seen_empty_list_is_not_first_run(tmp_path):
    (tmp_path / "seen.json").write_text("[]", encoding="utf-8")
    _, first_run = st.load_seen(tmp_path)
    assert first_run is False


def test_write_pending_does_not_touch_seen(tmp_path):
    st.write_pending(tmp_path, [notice("A")], first_run=True)
    assert (tmp_path / "pending.json").exists()
    assert not (tmp_path / "seen.json").exists()


def test_confirm_moves_pending_ids_to_seen(tmp_path):
    st.write_pending(tmp_path, [notice("A"), notice("B")], first_run=True)
    count = st.confirm_pending(tmp_path)
    assert count == 2
    seen, first_run = st.load_seen(tmp_path)
    assert seen == {"A", "B"}
    assert first_run is False
    assert not (tmp_path / "pending.json").exists()


def test_confirm_merges_with_existing_seen(tmp_path):
    (tmp_path / "seen.json").write_text(json.dumps(["OLD"]), encoding="utf-8")
    st.write_pending(tmp_path, [notice("NEW")], first_run=False)
    st.confirm_pending(tmp_path)
    seen, _ = st.load_seen(tmp_path)
    assert seen == {"OLD", "NEW"}


def test_confirm_without_pending_returns_zero(tmp_path):
    assert st.confirm_pending(tmp_path) == 0
    assert not (tmp_path / "seen.json").exists()


def test_confirm_twice_is_safe(tmp_path):
    st.write_pending(tmp_path, [notice("A")], first_run=True)
    assert st.confirm_pending(tmp_path) == 1
    assert st.confirm_pending(tmp_path) == 0
    seen, _ = st.load_seen(tmp_path)
    assert seen == {"A"}


def test_write_pending_overwrites_previous(tmp_path):
    st.write_pending(tmp_path, [notice("A")], first_run=True)
    st.write_pending(tmp_path, [notice("B")], first_run=True)
    st.confirm_pending(tmp_path)
    seen, _ = st.load_seen(tmp_path)
    assert seen == {"B"}


def test_mark_baseline_creates_empty_seen(tmp_path):
    st.mark_baseline(tmp_path)
    seen, first_run = st.load_seen(tmp_path)
    assert seen == set()
    assert first_run is False


def test_data_dir_is_home_dot_home_alimi(tmp_path, monkeypatch):
    monkeypatch.setattr(st.Path, "home", classmethod(lambda cls: tmp_path))
    result = st.data_dir()
    assert result == tmp_path / ".home-alimi"
    assert result.is_dir()


def test_data_dir_ignores_plugin_data_env(tmp_path, monkeypatch):
    # hook과 Bash가 항상 같은 폴더를 보도록 CLAUDE_PLUGIN_DATA는 쓰지 않는다.
    monkeypatch.setattr(st.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path / "other"))
    assert st.data_dir() == tmp_path / ".home-alimi"


def test_confirm_subset_keeps_rest_pending(tmp_path):
    st.write_pending(tmp_path, [notice("A"), notice("B")], first_run=True)
    assert st.confirm_pending(tmp_path, ids=["A"]) == 1
    seen, _ = st.load_seen(tmp_path)
    assert seen == {"A"}
    remaining = json.loads((tmp_path / "pending.json").read_text(encoding="utf-8"))
    assert remaining["ids"] == ["B"]
    assert [n["PAN_ID"] for n in remaining["notices"]] == ["B"]


def test_confirm_subset_then_rest(tmp_path):
    st.write_pending(tmp_path, [notice("A"), notice("B")], first_run=True)
    st.confirm_pending(tmp_path, ids=["A"])
    assert st.confirm_pending(tmp_path) == 1
    seen, _ = st.load_seen(tmp_path)
    assert seen == {"A", "B"}
    assert not (tmp_path / "pending.json").exists()


def test_confirm_unknown_ids_ignored(tmp_path):
    st.write_pending(tmp_path, [notice("A")], first_run=True)
    assert st.confirm_pending(tmp_path, ids=["ZZZ"]) == 0
    assert not (tmp_path / "seen.json").exists()
    assert (tmp_path / "pending.json").exists()
