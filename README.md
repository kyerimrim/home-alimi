# home-alimi

LH가 게시하는 청년 대상 임대주택(청년매입임대, 청년전세임대, 행복주택 등) 모집 공고 중 관심 지역·유형에 맞는 **신규** 공고만 카카오톡 나와의 채팅으로 알려 주는 Claude Code 플러그인입니다. 1차는 LH 공식 API만 지원합니다.

## 구성
| 파일 | 역할 |
|---|---|
| `skills/lh-setup` | 관심 지역·유형·상태를 질문으로 받아 `config.json` 저장 |
| `skills/lh-notice` | 신규 공고 확인 → 요약 → 카톡 발송 |
| `agents/lh-summarizer.md` | 공고별 한 줄 요약(읽기 전용) |
| `hooks/hooks.json` | 카톡 발송 전 길이 검사, 발송 성공 후 알림 완료 기록 |
| `v14_01_lh_fetch.py` | LH 목록 API 수집, 유형·지역·상태 필터, 짧은 URL |
| `v14_02_state.py` | `seen.json`·`pending.json` 관리 |
| `v14_03_check_new.py` | 신규 공고 확인 CLI |
| `v14_04_mark_seen.py` | PostToolUse hook: 발송한 공고만 `seen.json`에 기록 |
| `v14_05_save_config.py` | `/lh-setup`이 호출하는 설정 저장 CLI |
| `v14_06_message_guard.py` | PreToolUse hook: 빈 메시지·200자 초과 차단 |

## 동작 흐름
```
/lh-notice
 └ v14_03_check_new.py   LH API 수집 → 조건 필터 → seen에 없는 공고만 pending.json
 └ lh-summarizer agent   공고별 한 줄 요약
 └ 카톡 발송(최대 5건)    공고마다 메시지 1개 (요약 + 원문 링크, 200자 이내)
     ├ PreToolUse hook   빈 메시지·200자 초과면 차단
     └ PostToolUse hook  메시지의 panId를 읽어 그 공고만 seen.json에 기록
 └ 6건 이상이면 "외 N건" 안내 1회 → v14_04_mark_seen.py --all
```
- 최초 실행에는 현재 모집 중인 공고가 모두 신규로 잡힙니다.
- 발송이 실패하면 기록되지 않아 다음 실행에서 다시 신규로 잡힙니다.
- 카톡은 PlayMCP `KakaotalkChat-MemoChat` 도구를 씁니다. 카카오 앱 등록과 토큰 관리는 필요 없습니다.

## 준비
1. conda 환경 `claude`(Python 3.12): `pip install -r requirements.txt`
2. 공공데이터포털에서 아래 서비스를 활용신청하고 인증키를 `.env`에 `LH_API_KEY=`로 저장합니다(`.env.example` 참고).
   - 한국토지주택공사_분양임대공고문 조회 서비스 (15058530) — 사용 중
   - 한국토지주택공사 분양임대공고별 공급정보 조회 서비스 (15056765) — 아직 연동 전
3. claude.ai에 PlayMCP 「카카오톡 나챗방」을 연결합니다(플러그인에는 포함하지 않음).

## 설치
```
/plugin marketplace add C:\Users\Woori\Desktop\woori\14_claude\home-alimi
/plugin install home-alimi@home-alimi
/reload-plugins
```

## 사용
```
/home-alimi:lh-setup     관심 지역·유형·상태 설정 (처음 한 번)
/home-alimi:lh-notice    신규 공고 확인과 카톡 발송
```

## 상태 파일 (`~/.home-alimi/`)
`config.json`(설정), `seen.json`(이미 알린 공고 ID), `pending.json`(이번에 알릴 공고).
hook은 `CLAUDE_PLUGIN_DATA`를 받지만 Bash 실행은 받지 못해 서로 다른 폴더를 보는 문제가 있어서, 환경변수와 무관하게 홈 폴더로 고정했습니다. 알림을 처음부터 다시 받고 싶으면 `seen.json`을 지우면 됩니다.

## 알려진 한계
- **자격 판단 안 함**: LH 목록 API에는 연령·소득 조건이 없습니다. 알림의 원문 링크에서 직접 확인해야 합니다.
- **조회 구간 고정**: 날짜 파라미터는 서버가 무시하고 "오늘 기준 최근 2개월"을 조회합니다. 신규 판별은 날짜가 아니라 `seen.json`의 공고 ID로 합니다.
- **청년 유형 코드 없음**: "청년"은 공고 제목 키워드로 거릅니다. 제목에 "청년"이 없으면 `행복주택` 같은 세부유형명으로만 잡힙니다.
- **공급정보 API 미연동**: 승인 전이라 요약은 목록 필드(지역·유형·마감일)만 씁니다.
- **수동 실행**: 카톡 발송이 Claude 세션을 거쳐야 해서 무인 자동 실행은 안 됩니다.
- **카톡 도구 공유**: 같은 `KakaotalkChat-MemoChat`을 쓰는 다른 플러그인의 hook이 이 메시지를 막을 수 있습니다. `stock-plugin`은 증시 메시지(📈·KOSPI·KOSDAQ)만 검사하도록 고쳤습니다.
- 발송 성공 후 `seen.json` 자동 기록(PostToolUse hook)은 시뮬레이션으로만 검증했고, 설치 환경에서의 실제 기록은 확인하지 못했습니다.

## 다음 단계
- SH·GH 수집 모듈(공식 API가 없어 홈페이지 스크래핑 필요)
- 공급정보 API 승인 후 소재지·면적·가격을 요약에 반영

## 테스트
```bash
python -m pytest tests/
```
외부 API는 호출하지 않고 가짜 응답을 씁니다.
