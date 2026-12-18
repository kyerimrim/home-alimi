"""v14_03_check_new 테스트: 설정 → 수집 → 신규 판별 → pending 기록."""
import datetime
import json

import pytest

import v14_02_state as st
import v14_03_check_new as chk

TODAY = datetime.date(2026, 12, 18)
CONFIG = {
    "regions": [],
    "keywords": ["청년매입임대", "행복주택"],
    "statuses": ["공고중", "접수중"],
}


def make(pan_id, title="청년매입임대 모집", kind="매입임대", region="서울특별시",
         status="공고중"):
    return {
        "PAN_ID": pan_id, "PAN_NM": title, "AIS_TP_CD_NM": kind,
        "CNP_CD_NM": region, "PAN_SS": status, "PAN_NT_ST_DT": "2026.12.18",
        "CLSG_DT": "2026.12.30", "DTL_URL": f"https://x/{pan_id}",
        "SPL_INF_TP_CD": "050", "CCR_CNNT_SYS_DS_CD": "03",
        "UPP_AIS_TP_CD": "06", "AIS_TP_CD": "26", "ALL_CNT": "9",
    }


def write_config(path, cfg=CONFIG):
    (path / "config.json").write_text(
        json.dumps(cfg, ensure_ascii=False), encoding="utf-8")


def fetcher(rows):
    return lambda api_key, today: rows


def test_missing_config_raises(tmp_path):
    with pytest.raises(chk.ConfigError) as e:
        chk.run(tmp_path, "K", TODAY, fetch=fetcher([]))
    assert "lh-setup" in str(e.value)


def test_first_run_returns_all_matches_and_writes_pending(tmp_path):
    write_config(tmp_path)
    rows = [make("A"), make("B"), make("C", title="토지 공급", kind="토지")]
    result = chk.run(tmp_path, "K", TODAY, fetch=fetcher(rows))
    assert result["first_run"] is True
    assert {n["PAN_ID"] for n in result["notices"]} == {"A", "B"}
    assert result["count"] == 2
    assert (tmp_path / "pending.json").exists()
    assert not (tmp_path / "seen.json").exists()


def test_second_run_only_new(tmp_path):
    write_config(tmp_path)
    (tmp_path / "seen.json").write_text(json.dumps(["A"]), encoding="utf-8")
    rows = [make("A"), make("B")]
    result = chk.run(tmp_path, "K", TODAY, fetch=fetcher(rows))
    assert result["first_run"] is False
    assert [n["PAN_ID"] for n in result["notices"]] == ["B"]


def test_no_new_leaves_no_pending(tmp_path):
    write_config(tmp_path)
    (tmp_path / "seen.json").write_text(json.dumps(["A"]), encoding="utf-8")
    result = chk.run(tmp_path, "K", TODAY, fetch=fetcher([make("A")]))
    assert result["count"] == 0
    assert not (tmp_path / "pending.json").exists()


def test_stale_pending_removed_when_no_new(tmp_path):
    write_config(tmp_path)
    (tmp_path / "seen.json").write_text(json.dumps(["A"]), encoding="utf-8")
    st.write_pending(tmp_path, [make("OLD")], first_run=False)
    chk.run(tmp_path, "K", TODAY, fetch=fetcher([make("A")]))
    assert not (tmp_path / "pending.json").exists()


def test_first_run_with_zero_matches_creates_baseline(tmp_path):
    write_config(tmp_path)
    result = chk.run(tmp_path, "K", TODAY, fetch=fetcher([]))
    assert result["count"] == 0
    assert (tmp_path / "seen.json").exists()


def test_notice_fields_are_slimmed(tmp_path):
    write_config(tmp_path)
    result = chk.run(tmp_path, "K", TODAY, fetch=fetcher([make("A")]))
    notice = result["notices"][0]
    assert "ALL_CNT" not in notice
    assert notice["DTL_URL"] == "https://x/A"
    assert notice["SPL_INF_TP_CD"] == "050"


def test_region_filter_from_config(tmp_path):
    write_config(tmp_path, dict(CONFIG, regions=["경기도"]))
    rows = [make("A", region="서울특별시"), make("B", region="경기도")]
    result = chk.run(tmp_path, "K", TODAY, fetch=fetcher(rows))
    assert [n["PAN_ID"] for n in result["notices"]] == ["B"]


def test_invalid_config_raises(tmp_path):
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    with pytest.raises(chk.ConfigError):
        chk.run(tmp_path, "K", TODAY, fetch=fetcher([]))


def test_result_has_short_url_and_pending_path(tmp_path):
    write_config(tmp_path)
    row = make("A")
    row["DTL_URL"] = ("https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/"
                      "selectWrtancInfo.do?panId=A&ccrCnntSysDsCd=03"
                      "&uppAisTpCd=06&aisTpCd=26&mi=1026")
    result = chk.run(tmp_path, "K", TODAY, fetch=fetcher([row]))
    assert result["pending_path"] == str(tmp_path / "pending.json")
    assert "mi=" not in result["notices"][0]["short_url"]
    assert "panId=A" in result["notices"][0]["short_url"]
