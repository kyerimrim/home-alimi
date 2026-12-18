"""/lh-setup Skill이 호출하는 설정 저장 CLI.

사용 예:
    python v14_05_save_config.py --regions 서울 경기 \
        --keywords 청년매입임대 행복주택 --statuses 공고중 접수중
    python v14_05_save_config.py --show
"""
import argparse
import json
import sys
from pathlib import Path

import v14_02_state as st

CONFIG_FILE = "config.json"
VALID_STATUSES = ("공고중", "접수중", "접수마감", "상담요청", "정정공고중")


def _clean(values):
    """공백 항목을 빼고, 순서를 지키며 중복을 없앤다."""
    result = []
    for value in values:
        value = value.strip()
        if value and value not in result:
            result.append(value)
    return result


def save_config(directory, regions, keywords, statuses):
    """조건을 검증해 config.json에 저장한다. 잘못되면 ValueError."""
    regions, keywords, statuses = (
        _clean(regions), _clean(keywords), _clean(statuses))
    if not keywords:
        raise ValueError("주택 유형 키워드를 하나 이상 골라 주세요.")
    if not statuses:
        raise ValueError("공고 상태를 하나 이상 골라 주세요.")
    unknown = [s for s in statuses if s not in VALID_STATUSES]
    if unknown:
        raise ValueError(
            f"알 수 없는 공고 상태: {', '.join(unknown)} "
            f"(가능한 값: {', '.join(VALID_STATUSES)})")
    config = {"regions": regions, "keywords": keywords, "statuses": statuses}
    path = Path(directory) / CONFIG_FILE
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return config


def main(argv=None, directory=None):
    parser = argparse.ArgumentParser(description="home-alimi 설정 저장")
    parser.add_argument("--regions", nargs="*", default=[],
                        help="관심 지역(비우면 전체)")
    parser.add_argument("--keywords", nargs="*", default=[],
                        help="주택 유형 키워드")
    parser.add_argument("--statuses", nargs="*", default=[],
                        help="공고 상태")
    parser.add_argument("--show", action="store_true",
                        help="현재 설정만 출력")
    args = parser.parse_args(argv)
    directory = Path(directory) if directory else st.data_dir()

    if args.show:
        path = directory / CONFIG_FILE
        print(path.read_text(encoding="utf-8") if path.exists()
              else "설정 없음")
        return 0
    try:
        config = save_config(
            directory, args.regions, args.keywords, args.statuses)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(config, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    # Windows에서 파이프로 넘겨도 한글이 깨지지 않게 UTF-8로 고정한다.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
