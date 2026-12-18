"""v14_06_message_guard 테스트: 카톡 메시지 전송 직전 검사."""
import json

import v14_06_message_guard as g


def payload(message):
    return json.dumps({"tool_input": {"message": message}})


def test_short_message_allowed():
    assert g.check(payload("🏠 공고\nhttps://x")) is None


def test_exactly_200_allowed():
    assert g.check(payload("가" * 200)) is None


def test_201_blocked_with_count():
    reason = g.check(payload("가" * 201))
    assert "201" in reason
    assert "200" in reason


def test_empty_blocked():
    assert g.check(payload("  ")) is not None


def test_missing_message_blocked():
    assert g.check(json.dumps({"tool_input": {}})) is not None


def test_invalid_json_allowed():
    # 해석할 수 없는 입력으로 Claude를 막지 않는다.
    assert g.check("not json") is None


def test_main_exit_codes(capsys):
    assert g.run(payload("ok")) == 0
    assert g.run(payload("가" * 300)) == 2
    assert "200" in capsys.readouterr().err
