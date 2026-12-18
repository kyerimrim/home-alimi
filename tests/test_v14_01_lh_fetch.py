"""v14_01_lh_fetch 테스트. 외부 API는 호출하지 않고 가짜 get 함수를 쓴다."""
import datetime
import json
from pathlib import Path

import pytest
import requests

import v14_01_lh_fetch as lh

FIXTURE = Path(__file__).parent / "fixtures" / "list_page1.json"
TODAY = datetime.date(2026, 12, 18)


@pytest.fixture
def sample():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def notices(sample):
    return lh.parse_notices(sample)


def ids(items):
    return {n["PAN_ID"] for n in items}


class FakeResponse:
    """requests.Response 흉내."""

    def __init__(self, data, status=200):
        self.status_code = status
        self._data = data
        self.text = json.dumps(data, ensure_ascii=False)

    def json(self):
        return self._data


def page(rows, all_cnt):
    """목록 API 한 페이지 응답을 만든다."""
    rows = [dict(r, ALL_CNT=str(all_cnt)) for r in rows]
    return [{"dsSch": [{}]}, {"dsList": rows, "resHeader": [{"SS_CODE": "Y"}]}]


def error_body(code, msg="ERR"):
    return {"OpenAPI_ServiceResponse": {"cmmMsgHeader": {
        "errMsg": msg, "returnAuthMsg": msg, "returnReasonCode": str(code)}}}


# ---------- parse_notices ----------
def test_parse_notices_returns_rows(notices):
    assert len(notices) == 8
    assert "PAN_ID" in notices[0]


def test_parse_notices_empty_when_no_list():
    assert lh.parse_notices([{"dsSch": [{}]}]) == []


# ---------- matches_type ----------
def test_matches_title_keyword(notices):
    target = [n for n in notices if n["PAN_ID"] == "2015122300021221"][0]
    assert lh.matches_type(target, ["청년매입임대"])


def test_matches_ignores_spaces_in_title(notices):
    # 제목이 "청년 매입임대주택"처럼 띄어 써도 잡아야 한다.
    target = [n for n in notices if n["PAN_ID"] == "2015122300021212"][0]
    assert lh.matches_type(target, ["청년매입임대"])


def test_matches_type_name_keyword(notices):
    target = [n for n in notices if n["PAN_ID"] == "2015122300021228"][0]
    assert lh.matches_type(target, ["행복주택"])


def test_not_matches_other_type(notices):
    target = [n for n in notices if n["PAN_ID"] == "BN-0008174"][0]
    assert not lh.matches_type(target, ["청년매입임대", "행복주택"])


# ---------- filter_notices ----------
def test_filter_by_type_and_status(notices):
    result = lh.filter_notices(
        notices, regions=[], keywords=["청년매입임대", "행복주택"],
        statuses=["공고중", "접수중"])
    assert ids(result) == {
        "2015122300021228", "2015122300021221", "2015122300021212"}


def test_filter_by_region_substring(notices):
    result = lh.filter_notices(
        notices, regions=["경상남도"], keywords=["청년매입임대", "행복주택"],
        statuses=["공고중"])
    assert ids(result) == {"2015122300021228", "2015122300021221"}


def test_filter_nationwide_always_passes():
    n = {"PAN_ID": "X1", "PAN_NM": "청년매입임대 모집", "AIS_TP_CD_NM": "매입임대",
         "CNP_CD_NM": "전국", "PAN_SS": "공고중"}
    result = lh.filter_notices([n], regions=["서울특별시"],
                               keywords=["청년매입임대"], statuses=["공고중"])
    assert ids(result) == {"X1"}


def test_filter_excludes_closed_status():
    n = {"PAN_ID": "X2", "PAN_NM": "청년매입임대 모집", "AIS_TP_CD_NM": "매입임대",
         "CNP_CD_NM": "서울특별시", "PAN_SS": "접수마감"}
    assert lh.filter_notices([n], [], ["청년매입임대"], ["공고중", "접수중"]) == []


# ---------- find_new ----------
def test_find_new_excludes_seen(notices):
    result = lh.find_new(notices, {"2015122300021228", "BN-0008174"})
    assert "2015122300021228" not in ids(result)
    assert "BN-0008174" not in ids(result)
    assert len(result) == len(notices) - 2


def test_find_new_empty_seen_returns_all(notices):
    assert len(lh.find_new(notices, set())) == len(notices)


# ---------- fetch_notices ----------
def test_fetch_paginates_until_all_cnt(notices):
    calls = []
    responses = [page(notices[:5], 8), page(notices[5:], 8)]

    def fake_get(url, params=None, timeout=None):
        calls.append(params["PAGE"])
        return FakeResponse(responses[len(calls) - 1])

    result = lh.fetch_notices("KEY", TODAY, get=fake_get, sleep=lambda s: None)
    assert len(result) == 8
    assert calls == [1, 2]


def test_fetch_stops_on_empty_page(notices):
    responses = [page(notices[:3], 999), page([], 999)]
    n = {"i": 0}

    def fake_get(url, params=None, timeout=None):
        n["i"] += 1
        return FakeResponse(responses[n["i"] - 1])

    result = lh.fetch_notices("KEY", TODAY, get=fake_get, sleep=lambda s: None)
    assert len(result) == 3


def test_fetch_respects_max_pages(notices):
    def fake_get(url, params=None, timeout=None):
        return FakeResponse(page(notices[:2], 999))

    result = lh.fetch_notices("KEY", TODAY, get=fake_get, max_pages=3,
                              sleep=lambda s: None)
    assert len(result) == 6


def test_fetch_sends_decoded_key_and_dates(notices):
    seen = {}

    def fake_get(url, params=None, timeout=None):
        seen.update(params)
        seen["url"] = url
        seen["timeout"] = timeout
        return FakeResponse(page(notices, len(notices)))

    lh.fetch_notices("abc%2Bdef", TODAY, get=fake_get, sleep=lambda s: None)
    assert seen["ServiceKey"] == "abc+def"
    assert seen["PAN_NT_ST_DT"] == "2026.10.19"
    assert seen["CLSG_DT"] == "2026.12.18"
    assert seen["url"].endswith("/lhLeaseNoticeInfo1/lhLeaseNoticeInfo1")
    assert seen["timeout"]


def test_fetch_retries_on_timeout(notices):
    state = {"n": 0}
    slept = []

    def fake_get(url, params=None, timeout=None):
        state["n"] += 1
        if state["n"] == 1:
            raise requests.Timeout("느림")
        return FakeResponse(page(notices, len(notices)))

    result = lh.fetch_notices("KEY", TODAY, get=fake_get, sleep=slept.append)
    assert len(result) == 8
    assert state["n"] == 2
    assert len(slept) == 1


def test_fetch_raises_after_retries_exhausted():
    def fake_get(url, params=None, timeout=None):
        raise requests.ConnectionError("끊김")

    with pytest.raises(lh.LHApiError) as e:
        lh.fetch_notices("SECRETKEY", TODAY, get=fake_get, retries=3,
                         sleep=lambda s: None)
    assert "네트워크" in str(e.value)
    assert "SECRETKEY" not in str(e.value)


def test_fetch_unregistered_key_message():
    def fake_get(url, params=None, timeout=None):
        return FakeResponse(error_body(30, "SERVICE_KEY_IS_NOT_REGISTERED_ERROR"), 403)

    with pytest.raises(lh.LHApiError) as e:
        lh.fetch_notices("KEY", TODAY, get=fake_get, sleep=lambda s: None)
    assert "활용신청" in str(e.value)


def test_fetch_quota_exceeded_message():
    def fake_get(url, params=None, timeout=None):
        return FakeResponse(error_body(22, "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR"), 429)

    with pytest.raises(lh.LHApiError) as e:
        lh.fetch_notices("KEY", TODAY, get=fake_get, sleep=lambda s: None)
    assert "한도" in str(e.value)


def test_fetch_server_error_is_retried(notices):
    state = {"n": 0}

    def fake_get(url, params=None, timeout=None):
        state["n"] += 1
        if state["n"] == 1:
            return FakeResponse({"error": "boom"}, 500)
        return FakeResponse(page(notices, len(notices)))

    result = lh.fetch_notices("KEY", TODAY, get=fake_get, sleep=lambda s: None)
    assert len(result) == 8


# ---------- short_url ----------
def test_short_url_keeps_needed_params_only(notices):
    n = [x for x in notices if x["PAN_ID"] == "2015122300021221"][0]
    url = lh.short_url(n)
    assert url.startswith(
        "https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do?")
    assert "panId=2015122300021221" in url
    assert "ccrCnntSysDsCd=03" in url
    assert "mi=" not in url
    assert len(url) < len(n["DTL_URL"])


def test_short_url_falls_back_when_no_url():
    assert lh.short_url({"PAN_ID": "X"}) == ""
