# №009 — итоговая эксплуатационная проверка (ПМ04)

Фактическая дата выполнения24.11.2026 Europe/Moscow. Период ПМ04:23.11–13.12.2026. Проверяемая опубликованная версия: main/291aaa20bb1c2e00e334f9ec25fa25ecaeae26c4, [CI #10 success](https://github.com/ValentineNam/hexlet-quiz-platform/actions/runs/45423166085). Исходное рабочее дерево чистое. Фактическая эксплуатационная проверка не означает, что весь календарный период практики уже завершён.

## Цель и границы

Подтвердить воспроизводимость установки и работу опубликованной реализации №007–008a, повторить сопоставимые измерения, проверить восстановление и подготовить эксплуатационное руководство. Бизнес-код, зависимости, миграции и README не изменялись. Разрешённые новые результаты — диагностические скрипты и документы. Нет commit/push и перехода к010.

## Реализация проверки

1. Отдельный SSH clone main из GitHub, проверка SHA, отсутствие исходных node_modules/dist/.env. Новый отдельный pnpm store, frozen install с Node24.22.2/pnpm10.34.9.
2. Lint, typecheck,438 обычных тестов, build, format:check и diff --check на clean clone. Два отдельных изолированных PG-контейнера по очереди для operational/shutdown,5 DB-тестов в каждой серии (один набор5, не10 разных).
3. Реальный API из clean compiled main, Vite dev proxy и установленный Chrome159 headless/CDP с отдельным profile. POST/GET, один POST при обычном сохранении, просмотр, PG stop/start, восстановление, CSS-ширины320/375/430/768/1280 и PNG375/1280.
4. Сопоставимый benchmark: тот же752-byte payload, прогрев10 GET/10 POST, три повтора×50 в GET/POST×C1/C4, всего600 запросов; отдельно20 healthy ready.
5. Ошибки конфигурации, недопустимые HTTP-входы, opt-in/loopback, stop/start/pause/unpause, shared readiness deadline/late503, обычные и forced shutdown, новый API с прежними данными. Масштабный GC не повторялся.
6. Штатный dependency audit без обновлений и разбор применимости36 advisory по12 пакетам. Эксплуатационное руководство, сравнение трёх состояний и журнал.

## Компоненты и измеряемый путь

```mermaid
flowchart LR
  C[Chrome headless: реальный UI] --> V[Vite: loopback proxy]
  V --> A[NestJS: loopback API]
  P[Python bounded benchmark: прямой HTTP] --> A
  A --> R[Prisma]
  R --> D[Свой PostgreSQL 17.6]
```

Benchmark не включает Chrome/Vite; браузерный этап завершён до прогрева. PostgreSQL создаётся только своим диагностическим скриптом со случайным именем/паролем и фиксированным свободным loopback-портом; пользовательские БД/volume не затрагиваются.

## Фактические результаты и источники

- [Чистая установка и расхождения README](../practice/PM04/evidence/009-clean-install.md).
- [Полный установочный/HTTP/benchmark лог](../practice/PM04/evidence/009-checks.txt).
- [Сравнение007/008/008a-009](../practice/PM04/evidence/009-performance.md), [сырой JSON](../practice/PM04/evidence/009-results.json).
- [Надёжность/безопасность/дефекты](../practice/PM04/evidence/009-security-reliability.md), [shutdown-лог](../practice/PM04/evidence/009-shutdown-checks.txt), [JSON](../practice/PM04/evidence/009-shutdown-results.json).
- [Реальный Chrome](../practice/PM04/evidence/009-browser-verification.md), [DOM/Network JSON](../practice/PM04/evidence/009-browser-results.json).
- [Реестр dependency advisory](../practice/PM04/evidence/009-dependencies.md), [полный audit JSON](../practice/PM04/evidence/009-dependency-audit.json).
- [Проверка CI опубликованного SHA](../practice/PM04/evidence/009-ci.json). Новые локальные материалы009 этим CI не проверялись.
- [Эксплуатационное руководство](../operations.md).

Все600 измеряемых GET/POST успешны. Браузерный сценарий прошёл в двух попытках стенда. Первая общая попытка остановилась перед benchmark на assert прогрева; её JSON/PNG и FAILED-запись сохранены. После сброса клиентских простаивавших keep-alive соединений перед прогревом полный повтор прошёл; первичный статус не записан, причина не объявляется доказанной. Не было дополнительных скрытых изменений приложения.

## Выводы и ограничения

Работоспособность опубликованной локальной учебной версии воспроизведена. Новых подтверждённых критических функциональных дефектов в выполненных сценариях нет. Существенное замечание — advisory зависимостей: требуется отдельный согласованный анализ/обновление и повтор проверок, автоматического исправления не выполнено. Необязательные уточнения README перечислены в clean-install.

Материалы для итогов ПМ04 подготовлены; это технический результат на24.11, не заявление о завершении календарной практики и не разрешение публиковать приложение в интернет. Нет production capacity/SLA, полного security/accessibility audit, реальных смартфонов, ручной DevTools-проверки или supervisor. Данные только синтетические. Сохраняются неизвестный результат прерванного POST и ограничения JS watchdog/вечной raw операции. Собственные процессы/контейнеры очищены.

## Воспроизведение

После новой frozen установки и сборки отдельного опубликованного clone, с установленными Docker/Python3/Google Chrome:

```sh
python3 scripts/diagnostics/009-operational.py --repo /path/to/clean-clone --date YYYY-MM-DD --requests 50 --repeats 3 --output /path/to/new-evidence
python3 scripts/diagnostics/009-shutdown.py --repo /path/to/clean-clone --date YYYY-MM-DD --output /path/to/new-evidence
```

Всегда указывать фактическую дату и новый output для новой серии. Новый скрипт009 использует базовую методику008, но не меняет файлы исходных007–008a. Headless CDP driver009-browser.mjs запускается operational-скриптом автоматически. Исходники диагностических scripts не устанавливают зависимости и не меняют приложение.

## Полный перечень файлов №009

- `docs/operations.md`
- `docs/practice/PM04/evidence/009-browser-results-first-attempt.json`
- `docs/practice/PM04/evidence/009-browser-results.json`
- `docs/practice/PM04/evidence/009-browser-verification.md`
- `docs/practice/PM04/evidence/009-checks.txt`
- `docs/practice/PM04/evidence/009-chrome-1280-2026-11-24-first-attempt.png`
- `docs/practice/PM04/evidence/009-chrome-1280-2026-11-24.png`
- `docs/practice/PM04/evidence/009-chrome-375-2026-11-24-first-attempt.png`
- `docs/practice/PM04/evidence/009-chrome-375-2026-11-24.png`
- `docs/practice/PM04/evidence/009-ci.json`
- `docs/practice/PM04/evidence/009-clean-install.md`
- `docs/practice/PM04/evidence/009-dependencies.md`
- `docs/practice/PM04/evidence/009-dependency-audit.json`
- `docs/practice/PM04/evidence/009-performance.md`
- `docs/practice/PM04/evidence/009-results-first-attempt.json`
- `docs/practice/PM04/evidence/009-results.json`
- `docs/practice/PM04/evidence/009-security-reliability.md`
- `docs/practice/PM04/evidence/009-shutdown-checks.txt`
- `docs/practice/PM04/evidence/009-shutdown-results.json`
- `docs/practice/PM04/evidence/009-verification.json`
- `docs/practice/PM04/progress.md`
- `docs/tasks/009-final-operational-verification.md`
- `scripts/diagnostics/009-browser.mjs`
- `scripts/diagnostics/009-operational.py`
- `scripts/diagnostics/009-shutdown.py`

## 11.12.2026 — независимый аудит и точечные исправления

[Заключение](../practice/PM04/evidence/009-independent-audit.md) выявило два существенных дефекта diagnostic runner: completed=true при ошибке браузера/benchmark и оставшийся Chrome при завершении driver по timeout. В новой правке введены обязательные gates успеха, внешний supervisor process group/profile и8 standalone Python-regression tests. [Реализация и результаты](../practice/PM04/evidence/009-audit-fixes.md), [лог до/после и проверок](../practice/PM04/evidence/009-audit-fix-checks.txt), [настоящий Chrome timeout](../practice/PM04/evidence/009-audit-fix-chrome-timeout.json). Команда: python3 -B -m unittest discover -s scripts/diagnostics -p 'test*009*\*.py' -v. Эти8 запускаются отдельно от438 pnpm tests; CI#10 не выдаётся за проверку текущих незакоммиченных изменений.

Исходные ноябрьские результаты не заменены. Доступные логи read-only аудита, полный/prod dependency audit, native PostgreSQL18.4 и отрицательные controls сохранены отдельными009-independent-audit-\* файлами. Docker17.6-прогон11.12 был ограничен отсутствующим Colima socket; тесты на18.4/Chrome cleanup не объявляются его эквивалентом. Код приложения, package/lockfile, миграции и CI не меняются; commit/push не выполняются.

## 11.12.2026 — обработка неуспешного удаления контейнера

После финального ревью в оба диагностических скрипта добавлена проверка результата удаления. Сбой очистки запрещает успешный итог и записывается отдельно от первоначальной ошибки сценария. Поведение подтверждено шестью новыми тестовыми методами с контролируемыми ответами Docker. [Протокол](../practice/PM04/evidence/009-container-cleanup-fix.md).
