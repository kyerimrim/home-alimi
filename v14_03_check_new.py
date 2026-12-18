"""신규 공고 확인 CLI.

config.json 조건으로 LH 공고를 수집·필터하고, 아직 알리지 않은 공고를
pending.json에 쓴 뒤 JSON으로 출력한다. 카톡 발송과 seen 확정은 Skill·hook이 한다.
"""
import datetime
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

import v14_01_lh_fetch as lh
import v14_02_state as st

CONFIG_FILE = "config.json"
KEEP_FIELDS = (
    "PAN_ID", "PAN_NM", "AIS_TP_CD_NM", "CNP_CD_NM", "PAN_SS",
    "PAN_NT_ST_DT", "CLSG_DT", "DTL_URL", "SPL_INF_TP_CD",
    "CCR_CNNT_SYS_DS_CD", "UPP_AIS_TP_CD", "AIS_TP_CD",
)


class ConfigError(Exception):
    """설정 파일이 없거나 형식이 맞지 않을 때."""


def load_config(directory):
    """config.json을 읽고 필수 항목을 확인한다."""
    path = Path(directory) / CONFIG_FILE
    if not path.exists():
        raise ConfigError(
            "설정 파일이 없습니다. 먼저 /lh-setup 으로 관심 지역과 유형을 설정해 주세요.")
    config = json.loads(path.read_text(encoding="utf-8"))
    if not config.get("keywords") or not config.get("statuses"):
        raise ConfigError(
            "설정에 keywords 또는 statuses가 없습니다. /lh-setup 을 다시 실행해 주세요.")
    config.setdefault("regions", [])
    return config


def _slim(notice):
    """Skill에 넘길 필드만 남기고, 카톡용 짧은 URL을 붙인다."""
    slim = {k: notice[k] for k in KEEP_FIELDS if k in notice}
    slim["short_url"] = lh.short_url(notice)
    return slim


def run(directory, api_key, today, fetch=lh.fetch_notices):
    """신규 공고를 찾아 pending.json에 쓰고 결과 dict를 돌려준다."""
    config = load_config(directory)
    seen, first_run = st.load_seen(directory)
    rows = fetch(api_key, today)
    matched = lh.filter_notices(
        rows, config["regions"], config["keywords"], config["statuses"])
    new = [_slim(n) for n in lh.find_new(matched, seen)]
    if new:
        st.write_pending(directory, new, first_run)
    else:
        st.clear_pending(directory)
        if first_run:
            st.mark_baseline(directory)
    return {
        "first_run": first_run,
        "count": len(new),
        "pending_path": str(Path(directory) / st.PENDING_FILE),
        "notices": new,
    }


def main():
    directory = st.data_dir()
    load_dotenv(Path(__file__).parent / ".env")
    api_key = os.environ.get("LH_API_KEY")
    if not api_key:
        print("LH_API_KEY가 없습니다. .env 파일에 인증키를 넣어 주세요.",
              file=sys.stderr)
        return 1
    try:
        result = run(directory, api_key, datetime.date.today())
    except (ConfigError, lh.LHApiError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    # Windows에서 파이프로 넘겨도 한글이 깨지지 않게 UTF-8로 고정한다.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
