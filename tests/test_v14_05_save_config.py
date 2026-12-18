"""v14_05_save_config 테스트: /lh-setup이 호출하는 설정 저장 CLI."""
import json

import pytest

import v14_03_check_new as chk
import v14_05_save_config as sc


def read(tmp_path):
    return json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))


def test_save_writes_config(tmp_path):
    sc.save_config(tmp_path, ["서울", "경기"], ["청년매입임대", "행복주택"],
                   ["공고중", "접수중"])
    assert read(tmp_path) == {
        "regions": ["서울", "경기"],
        "keywords": ["청년매입임대", "행복주택"],
        "statuses": ["공고중", "접수중"],
    }


def test_saved_config_is_loadable_by_check_new(tmp_path):
    sc.save_config(tmp_path, [], ["행복주택"], ["공고중"])
    assert chk.load_config(tmp_path)["keywords"] == ["행복주택"]


def test_empty_regions_means_all(tmp_path):
    sc.save_config(tmp_path, [], ["행복주택"], ["공고중"])
    assert read(tmp_path)["regions"] == []


def test_duplicates_and_blanks_are_cleaned(tmp_path):
    sc.save_config(tmp_path, ["서울", "서울", " "], ["행복주택", "행복주택"],
                   ["공고중", "공고중"])
    cfg = read(tmp_path)
    assert cfg["regions"] == ["서울"]
    assert cfg["keywords"] == ["행복주택"]
    assert cfg["statuses"] == ["공고중"]


def test_empty_keywords_rejected(tmp_path):
    with pytest.raises(ValueError):
        sc.save_config(tmp_path, ["서울"], [], ["공고중"])
    assert not (tmp_path / "config.json").exists()


def test_empty_statuses_rejected(tmp_path):
    with pytest.raises(ValueError):
        sc.save_config(tmp_path, ["서울"], ["행복주택"], [])


def test_unknown_status_rejected(tmp_path):
    with pytest.raises(ValueError) as e:
        sc.save_config(tmp_path, [], ["행복주택"], ["없는상태"])
    assert "없는상태" in str(e.value)


def test_overwrites_existing_config(tmp_path):
    sc.save_config(tmp_path, ["서울"], ["행복주택"], ["공고중"])
    sc.save_config(tmp_path, ["부산"], ["청년매입임대"], ["접수중"])
    assert read(tmp_path)["regions"] == ["부산"]


def test_main_success(tmp_path, capsys):
    code = sc.main(["--regions", "서울", "경기", "--keywords", "행복주택",
                    "--statuses", "공고중"], tmp_path)
    assert code == 0
    assert read(tmp_path)["regions"] == ["서울", "경기"]
    assert "서울" in capsys.readouterr().out


def test_main_without_regions_means_all(tmp_path):
    code = sc.main(["--keywords", "행복주택", "--statuses", "공고중"], tmp_path)
    assert code == 0
    assert read(tmp_path)["regions"] == []


def test_main_invalid_returns_1(tmp_path, capsys):
    code = sc.main(["--keywords", "행복주택", "--statuses", "엉터리"], tmp_path)
    assert code == 1
    assert "엉터리" in capsys.readouterr().err
    assert not (tmp_path / "config.json").exists()


def test_main_show_prints_current(tmp_path, capsys):
    sc.save_config(tmp_path, ["서울"], ["행복주택"], ["공고중"])
    code = sc.main(["--show"], tmp_path)
    assert code == 0
    assert "행복주택" in capsys.readouterr().out


def test_main_show_without_config(tmp_path, capsys):
    code = sc.main(["--show"], tmp_path)
    assert code == 0
    assert "없음" in capsys.readouterr().out
