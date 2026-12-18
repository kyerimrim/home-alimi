"""seen.json / pending.json 상태 관리.

pending.json: 이번에 알릴 공고 (Python이 기록)
seen.json   : 이미 알린 공고 ID (카톡 발송 성공 후에만 hook이 확정)
"""
import json
from pathlib import Path

SEEN_FILE = "seen.json"
PENDING_FILE = "pending.json"


def data_dir():
    """상태 파일 폴더(~/.home-alimi). 없으면 만든다.

    hook은 CLAUDE_PLUGIN_DATA를 받지만 Bash에서 실행한 스크립트는 받지 못해
    서로 다른 폴더를 보게 된다. 그래서 환경변수와 무관하게 홈 폴더로 고정한다.
    """
    path = Path.home() / ".home-alimi"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_json(path, data):
    """임시 파일에 쓴 뒤 교체해, 쓰다 끊겨도 기존 파일이 깨지지 않게 한다."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(path)


def load_seen(directory):
    """(이미 알린 ID 집합, 최초 실행 여부)를 돌려준다. 파일이 없으면 최초 실행."""
    path = Path(directory) / SEEN_FILE
    if not path.exists():
        return set(), True
    return set(json.loads(path.read_text(encoding="utf-8"))), False


def _save_seen(directory, seen):
    _write_json(Path(directory) / SEEN_FILE, sorted(seen))


def mark_baseline(directory):
    """알릴 공고가 없어도 seen.json을 만들어 최초 실행 상태를 끝낸다."""
    seen, _ = load_seen(directory)
    _save_seen(directory, seen)


def write_pending(directory, notices, first_run):
    """이번에 알릴 공고를 pending.json에 쓴다. seen.json은 건드리지 않는다."""
    _write_json(Path(directory) / PENDING_FILE, {
        "first_run": first_run,
        "ids": [n["PAN_ID"] for n in notices],
        "notices": notices,
    })


def clear_pending(directory):
    """오래된 pending.json을 지운다."""
    (Path(directory) / PENDING_FILE).unlink(missing_ok=True)


def confirm_pending(directory, ids=None):
    """pending의 공고를 seen에 합친다. 확정한 개수를 돌려준다.

    ids를 주면 그 공고만 확정하고 나머지는 pending에 남긴다.
    ids가 없으면 pending 전체를 확정한다.
    """
    path = Path(directory) / PENDING_FILE
    if not path.exists():
        return 0
    pending = json.loads(path.read_text(encoding="utf-8"))
    targets = set(pending["ids"]) if ids is None else set(ids) & set(pending["ids"])
    if not targets:
        return 0
    seen, _ = load_seen(directory)
    _save_seen(directory, seen | targets)
    rest = [n for n in pending["notices"] if n["PAN_ID"] not in targets]
    if rest:
        write_pending(directory, rest, pending["first_run"])
    else:
        path.unlink()
    return len(targets)
