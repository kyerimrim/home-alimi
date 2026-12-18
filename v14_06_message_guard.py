"""PreToolUse hook: 카톡 메시지가 비었거나 200자를 넘으면 전송 전에 막는다."""
import json
import sys

MAX_LENGTH = 200


def check(stdin_text):
    """문제가 있으면 사유 문자열, 없으면 None을 돌려준다."""
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return None
    message = (payload.get("tool_input") or {}).get("message", "")
    if not message.strip():
        return "메시지가 비어 있습니다. 공고 요약과 URL을 넣어 다시 보내 주세요."
    if len(message) > MAX_LENGTH:
        return (f"메시지가 {len(message)}자입니다. {MAX_LENGTH}자 이내로 줄여 "
                "다시 보내 주세요. (요약을 짧게 하고 URL은 그대로 둡니다.)")
    return None


def run(stdin_text):
    """사유가 있으면 stderr로 알리고 2(차단)를 돌려준다."""
    reason = check(stdin_text)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


def main():
    text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    return run(text)


if __name__ == "__main__":
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
