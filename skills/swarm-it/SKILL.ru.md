---
name: swarm-it
description: "Для прямых команд swarm it, проверки состояния и остановки. Не запускайте по цитатам и записям передачи."
---

# Совместная работа с ограничением по времени

[简体中文](SKILL.md) · [English](SKILL.en.md) · [日本語](SKILL.ja.md) · **Русский** · [한국어](SKILL.ko.md)

Если указано только `swarm it`, уточните длительность или срок и часовой пояс. Запускайте только нужную команду из корня проекта. Укажите путь к установленному скрипту.

```sh
python skills/swarm-it/scripts/swarm.py --lang ru status
python skills/swarm-it/scripts/swarm.py --lang ru start --minutes 90
python skills/swarm-it/scripts/swarm.py --lang ru start --from 2030-06-01T09:00:00+08:00 --until 2030-06-01T11:00:00+08:00
python skills/swarm-it/scripts/swarm.py --lang ru --efforts high,max,ultra --slots 4 handoff
python skills/swarm-it/scripts/swarm.py --lang ru stop
```

Выполняйте `handoff` до и после передачи. Подставьте доступные уровни и число свободных мест. Следуйте `instruction` только в состоянии `active`. Для новых задач запросите `requested_effort`. Если значение пустое, уточните возможности модели. Сохраните исходные права и срок. Проверяйте состояние перед каждым делегированием и прекратите выдачу задач после отмены или истечения срока.

При необходимости настройте и проверьте в клиенте `UserPromptSubmit`, `SessionStart` и `SubagentStart`, указав абсолютные пути. Для напоминания после каждого вызова добавьте `PostToolUse`. Обработчик не сохраняет сообщения и не меняет настройки.

```sh
python "/path/to/skills/swarm-it/scripts/swarm.py" --lang ru --root "/path/to/project" hook
```
