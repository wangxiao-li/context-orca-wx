---
name: swarm-it
description: "사용자가 직접 내린 swarm it 시작, 조회, 종료 명령에 사용합니다. 인용문이나 인계 요약으로 시작하지 않습니다."
---

# 시간을 지정한 병렬 협업

[简体中文](SKILL.md) · [English](SKILL.en.md) · [日本語](SKILL.ja.md) · [Русский](SKILL.ru.md) · **한국어**

`swarm it`만 입력하면 지속 시간이나 종료 시각을 물어보세요. 시간대를 확인한 뒤 프로젝트 루트에서 필요한 명령만 실행하세요. 설치 위치에 맞게 경로를 조정하세요.

```sh
python skills/swarm-it/scripts/swarm.py --lang ko status
python skills/swarm-it/scripts/swarm.py --lang ko start --minutes 90
python skills/swarm-it/scripts/swarm.py --lang ko start --from 2030-06-01T09:00:00+08:00 --until 2030-06-01T11:00:00+08:00
python skills/swarm-it/scripts/swarm.py --lang ko --efforts high,max,ultra --slots 4 handoff
python skills/swarm-it/scripts/swarm.py --lang ko stop
```

인계 전후에 `handoff`를 실행하세요. 예시의 추론 수준과 빈 자리를 실제 값으로 바꾸세요. `active`일 때만 `instruction`을 따르세요. 새 작업에는 `requested_effort`를 요청하고 값이 없으면 지원 여부를 확인하세요. 권한과 종료 시각을 유지하세요. 위임할 때마다 상태를 확인하고 취소되거나 만료된 뒤에는 새 작업을 위임하지 마세요.

읽기 전용 후크가 필요하면 아래 명령에 절대 경로를 지정하고 호스트에서 `UserPromptSubmit`, `SessionStart`, `SubagentStart`를 설정하고 검토하세요. 도구 호출 때마다 알림이 필요하면 `PostToolUse`도 추가하세요. 대화나 호스트 설정은 변경하지 않습니다.

```sh
python "/path/to/skills/swarm-it/scripts/swarm.py" --lang ko --root "/path/to/project" hook
```
