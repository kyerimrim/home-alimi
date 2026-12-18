"""v14_04_mark_seen 테스트: PostToolUse hook으로 보낸 공고만 seen 확정."""
import json

import v14_02_state as st
import v14_04_mark_seen as ms

URL = ("https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do"
       "?panId={}&ccrCnntSysDsCd=03&uppAisTpCd=06&aisTpCd=26")


def payload(message, response=None):
    return json.dumps({
        "tool_name": "mcp__claude_ai_PlayMCP__KakaotalkChat-MemoChat",
        "tool_input": {"message": message},
        "tool_response": response if response is not None
        else {"content": [{"type": "text", "text": "ok"}]},
    })


def pending(tmp_path, ids=("A", "B")):
    st.write_pending(tmp_path, [{"PAN_ID": i} for i in ids], first_run=True)


def test_confirms_only_ids_in_message(tmp_path):
    pending(tmp_path)
    ms.handle(payload("🏠 공고 A\n" + URL.format("A")), tmp_path)
    seen, _ = st.load_seen(tmp_path)
    assert seen == {"A"}
    assert (tmp_path / "pending.json").exists()


def test_message_without_pan_id_does_nothing(tmp_path):
    pending(tmp_path)
    ms.handle(payload("📋 외 11건 더 있어요"), tmp_path)
    assert not (tmp_path / "seen.json").exists()


def test_error_response_does_not_confirm(tmp_path):
    pending(tmp_path)
    ms.handle(payload(URL.format("A"), {"isError": True, "content": []}),
              tmp_path)
    assert not (tmp_path / "seen.json").exists()
    assert (tmp_path / "pending.json").exists()


def test_error_text_response_does_not_confirm(tmp_path):
    pending(tmp_path)
    ms.handle(payload(URL.format("A"), "Error: 전송 실패"), tmp_path)
    assert not (tmp_path / "seen.json").exists()


def test_invalid_stdin_is_ignored(tmp_path):
    pending(tmp_path)
    assert ms.handle("not json", tmp_path) == 0
    assert not (tmp_path / "seen.json").exists()


def test_no_pending_is_noop(tmp_path):
    assert ms.handle(payload(URL.format("A")), tmp_path) == 0
    assert not (tmp_path / "seen.json").exists()


def test_confirm_all_flag(tmp_path):
    pending(tmp_path)
    assert ms.main(["--all"], tmp_path) == 0
    seen, _ = st.load_seen(tmp_path)
    assert seen == {"A", "B"}
