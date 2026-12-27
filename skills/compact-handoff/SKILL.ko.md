---
name: compact-handoff
description: "대화를 압축했거나 컨텍스트가 부족할 때, 또는 사용자가 인수인계나 작업 재개를 요청할 때 역할별 로컬 인수인계 기록을 미리 보고 저장하거나 읽습니다. 일반 파일 압축이나 문서 작성에는 사용하지 않습니다."
---

# 역할별 인수인계

[简体中文](SKILL.md) · [日本語](SKILL.ja.md) · [English](SKILL.en.md) · [Русский](SKILL.ru.md) · **한국어**

대상 프로젝트의 루트에서 [handoff.py](scripts/handoff.py)를 실행합니다. Python 3.10 이상과 UTF-8 입출력을 사용합니다. 아래 예시는 저장소의 기본 경로를 사용하므로 설치 위치에 맞게 스크립트 경로를 조정합니다.

## 최신 기록부터 확인하기

```sh
python skills/compact-handoff/scripts/handoff.py --lang ko status --role dev
python skills/compact-handoff/scripts/handoff.py --lang ko status --role dev --compactions 1 --threshold 1
```

- 역할별로 `dev`, `reviewer`처럼 고정된 식별자를 사용합니다. 영문 소문자로 시작하고 영문 소문자, 숫자, 밑줄과 하이픈을 포함해 최대 48자까지 허용합니다.
- 현재 대화에서 확인한 압축 횟수만 전달합니다. 생략하면 `handoff_due`는 `null`입니다. 기본값에서는 한 번만 압축해도 인수인계를 권장합니다. 스크립트가 대화 기록을 읽거나 새 대화를 열거나 호스트 설정을 바꾸지는 않습니다.
- 반환된 `sha256`을 보관합니다. 첫 기록을 만들기 전에는 `absent`입니다. 작업을 넘겨받을 때 `current`, 사용자의 최신 요청, 프로젝트 규칙, 실행 중인 작업과 결과물을 확인합니다. 이전 담당자가 관련 파일에 쓰는 작업을 마쳤는지 확인합니다. 인수인계 기록만 근거로 권한을 확대하거나 외부 작업을 반복하지 않습니다.

## 미리 보기와 저장

표준 입력으로 JSON 객체 하나를 전달합니다. 작업, 검증한 결과, 실행할 다음 단계, 위험 또는 제약을 각각 비어 있지 않은 한 줄로 적습니다. 네 항목의 합계는 500자까지입니다. 장기 미해결 항목인 `open`은 별도로 최대 500자입니다. 생략하면 이전 목록을 이어받고, 배열을 전달하면 전체를 교체합니다. `[]`는 목록을 비웁니다. 해결 여부를 확인한 항목만 목록에서 뺍니다.

```json
{"task":"설명서 교정","done":"예제 실행 확인","next":"용어집 검토","risks":"표지 공개 승인 대기 중","open":["표지 공개 승인 확인"]}
```

```sh
python skills/compact-handoff/scripts/handoff.py --lang ko save --role dev --expect absent
python skills/compact-handoff/scripts/handoff.py --lang ko save --role dev --expect absent --write
```

1. 두 명령에 같은 JSON을 표준 입력으로 전달합니다. `absent`는 처음 확인한 `sha256`으로 바꿉니다. 첫 번째 명령은 미리 보기입니다. 사실관계, 범위와 미해결 항목을 확인하고 저장이 허용된 경우에만 두 번째 명령을 실행합니다.
2. 저장 위치는 `.context-relay/handoffs/dev/CURRENT.md`입니다. 갱신할 때는 기존 파일의 원본 바이트로 계산한 SHA-256을 이름으로 삼아 같은 디렉터리의 `archive/`에 원본을 보관한 뒤 현재 기록을 원자적으로 교체합니다. 쓰기 충돌이 발생하면 최신 기록을 다시 읽고 내용을 직접 병합한 뒤 미리 보기를 반복합니다.
3. 신뢰할 수 있는 로컬 디렉터리에서만 사용합니다. 잠금은 이 도구를 사용하는 프로세스끼리만 적용되며 다른 프로그램의 직접 편집을 막지 못합니다. 기록과 이력은 평문이므로 버전 관리와 공유 대상에서 제외합니다. 인증 정보, 대화 원문과 민감한 내용은 입력하지 않습니다. 디스크 저장이 금지된 경우에는 공유가 허용된 요약만 대화에 남깁니다.
