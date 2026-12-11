# №009 — исправление двух существенных замечаний аудита

Фактическая дата11.12.2026 Europe/Moscow. HEAD291aaa2, main; материалы009 ещё не закоммичены. [Исходное заключение независимого аудита](009-independent-audit.md) сохранено отдельно вместе с доступными обезличенными логами и JSON. Это продолжение009, не новая игровая задача. Приложение, зависимости/lockfile и миграции не меняются.

## Изменения

**Общий результат.** Browser code проверяется сразу после завершения driver. Ненулевой код вызывает RuntimeError, основной except записывает completed=false/failure и повторно поднимает исключение, поэтому процесс выходит с ненулевым кодом. До benchmark при неуспешном браузере дело не доходит. Перед итоговым completed=true require_success повторно проверяет browser_exit==0 и performance_errors==0. Успех при fixture HTTP-ошибках больше не допускается. Успешные сценарии сохраняют прежние HTTP/игровые контракты.

**Владение браузером.** Python run_browser запускает Node-driver в новой session/process group. Supervisor создаёт собственный временный Chrome profile и передаёт его через QUIZ_DIAGNOSTIC_CHROME_PROFILE; driver использует его, но не удаляет чужой/внешний каталог. Вызов driver без supervisor сохраняет прежний самостоятельный profile/cleanup. В finally supervisor посылает SIGTERM только созданной группе, даёт ограниченный grace2с, при необходимости SIGKILL и ожидает driver с пределом2с. Затем TemporaryDirectory удаляет свой профиль даже при SIGKILL driver. Очистка выполняется и при нормальном exit, и при ненулевом exit, и при timeout/исключении. killall/пользовательский Chrome/пользовательские profile не используются.

Timeout driver по умолчанию100с сохранён; очистка добавляет не более примерно4с ожиданий плюс планировщик/файловое удаление. Это не абсолютный OS deadline при зависании ядра/файловой системы. Решение рассчитано на macOS/Linux POSIX и на запускаемые driver/Chrome, наследующие выделенную группу; намеренный выход сторонней программы в новую session не является проверяемым сценарием. Конфигурация приложения и его watchdog5000мс не менялись.

## Регрессионные тесты

Команда (Python standard library, без новых зависимостей):

```sh
python3 -B -m unittest discover -s scripts/diagnostics -p 'test_009_*.py' -v
```

8 тестовых методов:

1. Main browser-gate останавливается при кодах1/42 и сохраняет код результата.
2. Browser exit0 по-прежнему принимается.
3. Main completion-gate не выдаёт успех при1/5 ошибках benchmark.
4. Финальная проверка не принимает отсутствующий/ненулевой browser_exit.
5. Успешный общий результат сохранён.
6. Timeout завершает собственных stubborn child/driver и удаляет profile.
7. Exit0 driver не оставляет его ребёнка/profile.
8. Exit42 driver не оставляет его ребёнка/profile.

Проверки результата исполняют фактические узлы main из AST, включая подключение gates, а не переписанную формулу из теста. Проверки процессов используют реальные отдельные Python driver/child; child игнорирует SIGTERM, чтобы проверить fallback SIGKILL. Это не mock-тест «вызвали kill»: проверяется отсутствие живого PID и profile. Тестовый finally очищает свои процессы и при ожидаемых before-failures. Zombie OS-state не считается живым ребёнком. Короткие control-процессы не являются Chrome/UI/DB-сценарием.

**До исправления:** запуск8 методов —2 успешны,6 методов с падениями,9 failure-записей с учётом subtests; exit1. Воспроизведены оба замечания, не import/missing-function ошибки.

**После исправления:**8/8 успешны, exit0. Полный вывод до/после — [009-audit-fix-checks.txt](009-audit-fix-checks.txt). Эти8 не входят в438 pnpm-тестов. CI#10 относится к опубликованному291aaa2 и не выполнял этот новый Python-набор; отдельно запускать его обязательно при изменениях diagnostic runner.

## Настоящий Chrome после исправления

Установленный headless Chrome проверен с отдельным профилем: supervisor timeout0.75с, cleanup grace1с. Получен ожидаемый TimeoutExpired, полный вызов занял806.897мс, оставшихся собственных driver/Chrome процессов0. [Фактический JSON](009-audit-fix-chrome-timeout.json). Это исправление пути очистки, не повтор редактора/БД и не новое подтверждение всех ширин интерфейса.

## Проверки и сохранность доказательств

Полный проектный прогон и отдельные Python-regressions записываются с фактическими exit-кодами в новый009-audit-fix-checks.txt. Ноябрьские009-checks/results/dependency-audit и свидетельства007–008a не перезаписываются. Свежий audit11.12 (41 полный/17 prod) архивирован отдельно; зависимости не обновляются. На native PostgreSQL18.4 аудитор проверил5 DB-тестов и stop/start до исправления диагностических скриптов; это не17.6 Docker и не повтор после изменения runner.

В момент аудита Docker/Colima недоступны; полный Docker17.6 browser/pause/shutdown/benchmark не объявляется заново успешным. Реальные standalone process/Chrome timeout regressions не требуют Docker и выполнены. Все фактические ограничения сохранились в исходном заключении.

Commit/push не выполнялись;010 не начинается.

## Итоговый прогон после исправления

11.12.2026: pnpm install --frozen-lockfile, pnpm lint, pnpm typecheck, pnpm test (438/438), отдельный Python-набор (8/8), pnpm build, pnpm format:check и git diff --check — все exit0. Полный вывод сохранён в009-audit-fix-checks.txt. Регрессии требуют Python3.9+ (ast.unparse); фактически использован Python3.13. Новых зависимостей не установлено, версии package/lockfile не менялись. После окончательных документальных дополнений повторяются форматирование и проверка новых текстов.

### Файлы текущего исправления и архива аудита

- `docs/operations.md`
- `docs/practice/PM04/evidence/009-audit-fix-checks.txt`
- `docs/practice/PM04/evidence/009-audit-fix-chrome-timeout.json`
- `docs/practice/PM04/evidence/009-audit-fixes.md`
- `docs/practice/PM04/evidence/009-independent-audit-checks.txt`
- `docs/practice/PM04/evidence/009-independent-audit-dependencies-prod.json`
- `docs/practice/PM04/evidence/009-independent-audit-dependencies.json`
- `docs/practice/PM04/evidence/009-independent-audit-native-db.json`
- `docs/practice/PM04/evidence/009-independent-audit-negative-controls.json`
- `docs/practice/PM04/evidence/009-independent-audit-summary.json`
- `docs/practice/PM04/evidence/009-independent-audit.md`
- `docs/practice/PM04/progress.md`
- `docs/tasks/009-final-operational-verification.md`
- `scripts/diagnostics/009-browser.mjs`
- `scripts/diagnostics/009-operational.py`
- `scripts/diagnostics/test_009_operational.py`
