# context-orca-wx

[简体中文](README.md) · [日本語](README.ja.md) · [English](README.en.md) · [Русский](README.ru.md) · **한국어**

새 대화에서도 검증을 마친 지점부터 작업을 이어 가세요. 독립적으로 실행할 수 있는 Python 스크립트 네 개와 AI 코딩 도우미용 스킬 안내를 제공합니다.

[프로젝트 적용 안내](examples/WORKFLOW.ko.md) · [MIT](LICENSE)

| 궁금한 점 | 사용할 스킬 | 확인할 내용 |
| --- | --- | --- |
| 컨텍스트가 거의 찼을 때 어떤 규칙을 다시 읽어야 할까요? | [context-budget](skills/context-budget/SKILL.ko.md) | 사용량, 체크포인트, 스킬 검색과 규칙 원문 위치 |
| 새 세션에서 이전 작업의 진척도를 어떻게 확인할까요? | [compact-handoff](skills/compact-handoff/SKILL.ko.md) | 역할별 인수인계 네 항목, 미해결 과제와 버전 이력 |
| “그럼 지난달은요?”라는 질문의 의도를 어떻게 기록할까요? | [intent-inbox](skills/intent-inbox/SKILL.ko.md) | 기본적으로 꺼져 있는 로컬 수집함에서 해석 수정, 항목 제외와 승인된 용도별 내보내기 |
| 인계 후에도 종료 시각을 유지하려면? | [swarm-it](skills/swarm-it/SKILL.ko.md) | 협업 시간을 공유하고 모델별로 지원되는 최고 추론 수준 요청 |

## 저장소 받기

```sh
git clone https://github.com/wangxiao-li/context-orca-wx.git
cd context-orca-wx
```

이전 이름으로 복제했다면 기존 디렉터리에서 `git remote set-url origin https://github.com/wangxiao-li/context-orca-wx.git`을 실행하세요. 기존 인수인계 기록과 의도 데이터를 계속 사용할 수 있도록 상태 디렉터리는 `.context-relay/`로 유지합니다.

## 1분 만에 사용해 보기

Python 3.10 이상과 표준 라이브러리만 있으면 됩니다. 저장소 루트에서 다음 명령을 실행하세요. 모두 읽기 전용이며 의도 수집을 켜거나 인수인계 기록을 쓰거나 네트워크에 연결하지 않습니다.

```sh
python skills/context-budget/scripts/budget.py --lang ko status --input 62000 --window 100000
python skills/context-budget/scripts/budget.py --lang ko find "인수인계"
python skills/compact-handoff/scripts/handoff.py --lang ko status --role dev --compactions 1
python skills/intent-inbox/scripts/inbox.py --lang ko --session demo status
```

첫 명령은 노란색 상태, 사용률 62%와 `checkpoint: true`를 반환합니다. 짧은 체크포인트를 남길 시점입니다. 두 번째 명령은 인수인계 스킬을 찾습니다. 처음 실행할 때 세 번째 명령의 `sha256`은 `absent`이고 마지막 명령은 `{"enabled": false}`를 반환합니다.

## 체크포인트에서 다음 세션까지

**1. 실제 사용량으로 인계 시점을 정합니다.** 기본값은 40% 미만이면 녹색, 40~65%면 노란색, 65%를 초과하면 빨간색입니다. 도구 호출이 12회에 이르거나 `--milestone`을 지정하면 최소 노란색입니다. 입력량을 모르면 사용률도 미상으로 둡니다. 호스트가 자동 알림을 지원한다면 [사용량 예시](examples/metrics.json)를 `notify`에 전달할 수 있습니다. 사용률이 60%에 이르면 세션별로 압축 구간당 한 번만 알립니다.

**2. 규칙 번호로 원문을 확인합니다.** 먼저 목록을 살펴보고 필요한 부분만 읽습니다. 저장소에 포함된 예시 대신 프로젝트 규칙을 쓰려면 하위 명령 앞에 `--rules FILE`을 추가하세요. 검증은 규칙의 본문과 위치가 일치하는지만 확인합니다.

```sh
python skills/context-budget/scripts/budget.py --lang ko rules
python skills/context-budget/scripts/budget.py --lang ko rules 2.A
python skills/context-budget/scripts/budget.py --lang ko evidence 2.A | python skills/context-budget/scripts/budget.py --lang ko verify
```

**3. 인수인계 내용을 미리 봅니다.** [가상 작업](examples/handoff.ko.json)을 이용해 아래 두 방식 중 하나를 실행하세요. 처음 기록할 때 버전 식별자는 `absent`입니다. 이미 기록이 있다면 먼저 `status`를 확인하고 내용을 합친 다음 `absent`를 반환된 해시로 바꾸세요.

```sh
# Bash
python skills/compact-handoff/scripts/handoff.py --lang ko save --role dev --expect absent < examples/handoff.ko.json
```

```powershell
# PowerShell
$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 examples/handoff.ko.json | python skills/compact-handoff/scripts/handoff.py --lang ko save --role dev --expect absent
```

**4. 확인 후 저장합니다.** `save`에 `--write`를 추가해야 파일이 저장됩니다. 다음 세션에서 `status --role dev`를 다시 실행하면 작업, 완료한 내용, 다음 단계, 위험 요소와 장기 미해결 항목을 확인할 수 있습니다. 버전이 충돌하면 덮어쓰지 않습니다. 이전 기록은 역할별 `archive/`에 보관합니다. 인수인계만으로 외부 작업을 수행할 권한이 생기지는 않습니다.

## 선택 기능인 의도 수집

사용자가 명확하게 요청한 내용만 기록합니다. 스크립트는 대화를 감시하지 않습니다. [입력 예시](examples/intent.ko.json)를 표준 입력으로 `single`에 한 번 전달하거나 세션에서 `start`를 실행한 뒤 `capture`로 등록하세요. 먼저 `show`로 검토하고 버전 번호로 승인합니다. 수정하면 승인이 초기화됩니다. 기본 용도는 개인 보관이며 학습과 평가는 따로 지정해야 합니다. 자세한 절차는 [검토와 내보내기](skills/intent-inbox/SKILL.ko.md)를 참고하세요.

## 프로젝트에 적용하기

- 명령줄에서만 사용한다면 대상 프로젝트의 루트에서 스크립트의 전체 경로로 실행하세요. 현재 디렉터리가 데이터 저장의 기준이 됩니다.
- `python tools/export_skills.py --lang ko --out ./my-skills`를 실행하면 새 디렉터리에 설치 가능한 한국어 스킬 네 개가 생성됩니다. 기존에 같은 이름의 스킬이 있는지 확인한 뒤 원하는 폴더를 통째로 `SKILL.md`를 지원하는 도우미의 스킬 디렉터리에 복사하세요.
- `--lang ko`는 한국어 도움말, 안내 메시지, 예제 규칙과 스킬 목록을 선택합니다. 명령 옵션과 JSON 키는 그대로 유지됩니다.
- [프로젝트 적용 안내](examples/WORKFLOW.ko.md)에서 단계별 읽기, 사용량 이벤트 형식과 목록 관리 방법을 확인하세요. 호스트 어댑터 없이도 수치를 직접 전달할 수 있습니다. 자동으로 대화 로그를 찾거나 세션을 시작하거나 도우미 설정을 변경하지 않습니다.

## 데이터와 테스트

상태는 현재 디렉터리의 `.context-relay/`에 **평문**으로 저장됩니다. 다른 프로젝트에서도 이 디렉터리와 내보낸 파일을 버전 관리에서 제외하세요. 수집을 중지하거나 항목을 제외해도 이력은 남습니다. 이미 내보낸 파일은 자동으로 갱신되지 않습니다. 신뢰할 수 있는 로컬 디렉터리만 사용하고 비밀 정보나 개인 정보는 입력하지 마세요.

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
```

테스트는 가상 데이터와 별도의 임시 디렉터리를 사용합니다. 결과를 저장할 기존 디렉터리를 `RELAY_TEST_DIR`로 지정할 수 있습니다.
