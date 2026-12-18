"""PostToolUse hook: 카톡 발송에 성공한 공고만 pending에서 seen으로 확정한다.

메시지 안의 URL에서 panId를 읽어 그 공고만 확정한다. 공고마다 메시지를
따로 보내도, 보내지 않은 공고가 알림 완료로 처리되지 않는다.
`--all`은 '외 N건' 안내 메시지를 보낸 뒤 Skill이 남은 공고를 확정할 때 쓴다.
"""
import json
import re
import sys

import v14_02_state as st

PAN_ID_PATTERN = re.compile(r"panId=([^&\s]+)")


def _is_error(response):
    """도구 응답이 실패를 뜻하는지 본다."""
    if isinstance(response, dict):
        return bool(response.get("isError") or response.get("is_error"))
    if isinstance(response, str):
        return response.strip().lower().startswith("error")
    return False


def handle(stdin_text, directory):
    """hook 입력(JSON 문자열)을 처리한다. 항상 0을 돌려 Claude를 막지 않는다."""
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return 0
    if _is_error(payload.get("tool_response")):
        return 0
    message = (payload.get("tool_input") or {}).get("message", "")
    ids = PAN_ID_PATTERN.findall(message)
    if ids:
        st.confirm_pending(directory, ids=ids)
    return 0


def main(argv=None, directory=None):
    argv = sys.argv[1:] if argv is None else argv
    directory = directory or st.data_dir()
    if "--all" in argv:
        st.confirm_pending(directory)
        return 0
    # Windows 기본 인코딩(cp949)에 영향받지 않게 UTF-8로 직접 읽는다.
    text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    return handle(text, directory)


if __name__ == "__main__":
    sys.exit(main())
