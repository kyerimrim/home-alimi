"""LH 분양임대공고문 목록 API 수집·필터 모듈.

공공데이터포털 '한국토지주택공사_분양임대공고문 조회 서비스'(15058530)를 호출해
공고를 모으고, 유형·지역·상태로 거르고, 이미 알린 공고를 뺀다.
"""
import datetime
import re
import time
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

import requests

LIST_URL = (
    "https://apis.data.go.kr/B552555/lhLeaseNoticeInfo1/lhLeaseNoticeInfo1"
)
PAGE_SIZE = 50
TIMEOUT_SEC = 15
LOOKBACK_DAYS = 60

# 공공데이터포털 공통 오류 코드 → 초보자용 안내
ERROR_MESSAGES = {
    "10": "요청 파라미터가 잘못되었습니다.",
    "12": "API 주소가 잘못되었거나 폐기된 서비스입니다.",
    "20": "이 인증키로는 서비스에 접근할 수 없습니다.",
    "22": "하루 호출 한도를 넘었습니다. 내일 다시 시도해 주세요.",
    "30": ("등록되지 않은 인증키입니다. 공공데이터포털에서 해당 서비스를 "
           "활용신청했는지, 승인되었는지 확인해 주세요."),
    "31": "인증키 사용 기간이 만료되었습니다. 포털에서 연장해 주세요.",
}


class LHApiError(Exception):
    """LH API 호출 실패. 메시지에는 인증키를 넣지 않는다."""


def parse_notices(data):
    """API 응답(JSON)에서 공고 목록(dsList)만 꺼낸다."""
    rows = []
    for block in data:
        rows.extend(block.get("dsList", []))
    return rows


def _normalize(text):
    """공백을 모두 없앤다. '청년 매입임대'도 '청년매입임대'로 잡기 위함."""
    return re.sub(r"\s+", "", text or "")


def matches_type(notice, keywords):
    """공고명 또는 세부유형명에 키워드가 하나라도 들어 있는지 본다."""
    title = _normalize(notice.get("PAN_NM"))
    type_name = _normalize(notice.get("AIS_TP_CD_NM"))
    return any(
        _normalize(k) in title or _normalize(k) in type_name for k in keywords
    )


def _matches_region(notice, regions):
    """관심 지역이 비어 있으면 전부, '전국' 공고는 항상 통과시킨다."""
    if not regions:
        return True
    name = notice.get("CNP_CD_NM", "")
    return name == "전국" or any(r in name for r in regions)


def filter_notices(notices, regions, keywords, statuses):
    """유형·지역·공고상태 조건에 모두 맞는 공고만 남긴다."""
    return [
        n for n in notices
        if matches_type(n, keywords)
        and _matches_region(n, regions)
        and n.get("PAN_SS") in statuses
    ]


URL_KEEP_PARAMS = ("panId", "ccrCnntSysDsCd", "uppAisTpCd", "aisTpCd")


def short_url(notice):
    """상세 URL에서 공고를 여는 데 필요한 파라미터만 남겨 카톡 글자 수를 줄인다."""
    url = notice.get("DTL_URL")
    if not url:
        return ""
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    keep = [(k, query[k][0]) for k in URL_KEEP_PARAMS if k in query]
    return f"{parts.scheme}://{parts.netloc}{parts.path}?{urlencode(keep)}"


def find_new(notices, seen_ids):
    """이미 알린 공고(PAN_ID)를 뺀 신규 공고만 돌려준다."""
    return [n for n in notices if n["PAN_ID"] not in seen_ids]


def _error_code(response):
    """오류 응답(JSON 또는 XML)에서 returnReasonCode를 꺼낸다."""
    try:
        body = response.json()
        header = body["OpenAPI_ServiceResponse"]["cmmMsgHeader"]
        return str(header["returnReasonCode"])
    except (ValueError, KeyError, TypeError):
        match = re.search(
            r"<returnReasonCode>(\d+)</returnReasonCode>", response.text)
        return match.group(1) if match else None


def _request_page(get, params, retries, sleep):
    """한 페이지를 요청한다. 네트워크 오류와 5xx는 재시도한다."""
    for attempt in range(retries):
        try:
            response = get(LIST_URL, params=params, timeout=TIMEOUT_SEC)
        except requests.RequestException:
            if attempt == retries - 1:
                raise LHApiError(
                    "네트워크 오류로 LH API에 연결하지 못했습니다. "
                    "인터넷 연결을 확인한 뒤 다시 시도해 주세요.")
            sleep(2 ** attempt)
            continue
        if response.status_code >= 500:
            if attempt == retries - 1:
                raise LHApiError(
                    f"LH API 서버 오류({response.status_code})입니다. "
                    "잠시 후 다시 시도해 주세요.")
            sleep(2 ** attempt)
            continue
        if response.status_code != 200:
            code = _error_code(response)
            raise LHApiError(ERROR_MESSAGES.get(
                code, f"LH API 오류입니다. (HTTP {response.status_code}, "
                      f"코드 {code})"))
        try:
            data = response.json()
        except ValueError:
            raise LHApiError("LH API 응답을 해석하지 못했습니다.")
        if isinstance(data, dict):
            code = _error_code(response)
            raise LHApiError(ERROR_MESSAGES.get(
                code, f"LH API 오류입니다. (코드 {code})"))
        return data
    raise LHApiError("LH API 호출에 실패했습니다.")


def fetch_notices(api_key, today, get=requests.get, max_pages=20, retries=3,
                  sleep=time.sleep):
    """목록 API를 페이지 끝까지 호출해 공고 전체를 모은다.

    날짜 파라미터(PAN_NT_ST_DT, CLSG_DT)는 필수라 형식만 맞춰 보낸다.
    실제 확인 결과 서버는 값을 무시하고 '오늘 기준 최근 2개월'을 조회한다.
    """
    start = today - datetime.timedelta(days=LOOKBACK_DAYS)
    params = {
        # 포털에서 받은 키가 이미 URL 인코딩된 경우 이중 인코딩을 막는다.
        "ServiceKey": unquote(api_key),
        "PG_SZ": PAGE_SIZE,
        "PAN_NT_ST_DT": start.strftime("%Y.%m.%d"),
        "CLSG_DT": today.strftime("%Y.%m.%d"),
    }
    collected = []
    for page_no in range(1, max_pages + 1):
        data = _request_page(
            get, dict(params, PAGE=page_no), retries, sleep)
        rows = parse_notices(data)
        if not rows:
            break
        collected.extend(rows)
        if len(collected) >= int(rows[0].get("ALL_CNT", 0)):
            break
    return collected
