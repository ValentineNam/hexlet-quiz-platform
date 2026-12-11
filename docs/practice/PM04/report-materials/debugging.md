# Отладка, модификации и листинги

| Работа                     | Исходное проявление                                                                                       | Изменение и проверка                                                                                                                                                                     |
| -------------------------- | --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| № 008. Запуск              | Недопустимый порт диагностировался как проблема с PostgreSQL                                              | Проверка порта в диапазоне 1–65535 до инициализации NestJS. Тесты запуска и безопасного сообщения. [Протокол](../evidence/008-modification.md)                                           |
| № 008a. Readiness          | Поздние проверки на зависшей операции накапливали подписки                                                | Один результат и один дедлайн. Четыре поздние серии и GC-модель на 15 000 вызовов. [Память и регрессии](../evidence/008a-memory-shutdown.md)                                             |
| № 008a. Shutdown           | При зависшем PostgreSQL процесс не завершался в пределах контрольного времени                             | Watchdog завершает API с кодом 1 после 5 секунд. Проверено на отдельном PostgreSQL и на тестовом NestJS hook. [Память и shutdown](../evidence/008a-memory-shutdown.md)                   |
| № 009. Итоговый статус     | В контрольном опыте выход browser-driver с кодом 42 и пять имитированных ответов 404 дали completed: true | Добавлены проверки выхода браузера и ошибок измерений. [Отрицательные сценарии](../evidence/009-independent-audit-negative-controls.json), [исправление](../evidence/009-audit-fixes.md) |
| № 009. Очистка Chrome      | После остановки driver собственный Chrome продолжал работу                                                | Внешний supervisor владеет группой процессов и временным профилем. Повтор с реальным Chrome подтвердил очистку. [Проверка таймаута](../evidence/009-audit-fix-chrome-timeout.json)       |
| № 009. Удаление контейнера | Ошибка docker rm могла оставить completed: true                                                           | Итог учитывает удаление контейнера. Отдельное поле очистки сохраняет первичную причину сбоя. [Проверки](../evidence/009-container-cleanup-fix.md)                                        |

Фрагменты для листингов. Номера относятся к состоянию файлов на 11.12.2026.

| Листинг                   | Источник и диапазон                                              | Что поясняет                                                       |
| ------------------------- | ---------------------------------------------------------------- | ------------------------------------------------------------------ |
| Проверка порта            | apps/api/src/startup-config.ts, строки 8–16                      | Значение по умолчанию и ограничения ввода                          |
| Общий результат readiness | apps/api/src/database/readiness.service.ts, строки 10–26         | Переиспользование Promise и освобождение состояния после ответа БД |
| Watchdog завершения       | apps/api/src/shutdown-watchdog.ts, строки 19–36                  | Единый дедлайн от первого сигнала                                  |
| Очистка Chrome            | scripts/diagnostics/009-operational.py, строки 31–61             | Владение отдельной группой и профилем                              |
| Обработка ошибок прогона  | scripts/diagnostics/009-operational.py, строки 348–353 и 475–489 | Ошибка обязательного этапа исключает общий успех                   |

### Проверка порта

Файл `apps/api/src/startup-config.ts`, строки 8–16.

```ts
export function readPort(value: string | undefined): number {
  if (value === undefined) return 3000;
  const text = value.trim();
  if (!/^\d+$/.test(text)) throw new PortConfigurationError();
  const port = Number(text);
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    throw new PortConfigurationError();
  return port;
}
```

### Общий результат readiness

Файл `apps/api/src/database/readiness.service.ts`, строки 10–26.

```ts
  isReady(): Promise<boolean> {
    if (this.inFlight) return this.inFlight.result;
    let resolve!: (ready: boolean) => void;
    const state = {
      result: new Promise<boolean>((yes) => {
        resolve = yes;
      }),
    };
    this.inFlight = state;
    // One deadline/result per DB operation. After timeout the resolved false is
    // reused, without attaching more reactions to an unresolved Prisma promise.
    const timer = setTimeout(() => resolve(false), 1500);
    const complete = (ready: boolean) => {
      clearTimeout(timer);
      resolve(ready); // A late completion cannot change an already resolved false.
      if (this.inFlight === state) this.inFlight = undefined;
    };
```

### Дедлайн процесса

Файл `apps/api/src/shutdown-watchdog.ts`, строки 19–36.

```ts
const begin = () => {
  if (stopping) return;
  stopping = true;
  timer = setTimeout(() => {
    dispose();
    console.error(
      `SHUTDOWN_DEADLINE: штатное завершение API не завершилось за ${SHUTDOWN_DEADLINE_MS} мс; принудительная остановка.`,
    );
    runtime.exit(1);
  }, SHUTDOWN_DEADLINE_MS);
  // Must not keep an otherwise gracefully closed process alive.
  timer.unref();
};
// Once is essential: Nest re-sends the original signal after cleanup; our
// listener must already be gone so that normal signal termination still works.
runtime.prependOnceListener('SIGTERM', begin);
runtime.prependOnceListener('SIGINT', begin);
runtime.once('exit', dispose);
```

### Проверка итогового результата

Файл `scripts/diagnostics/009-operational.py`, строки 475–489.

```python
        cleanup_failure = None
        if created:
            cleanup_failure = remove_owned_container(run, name, password)
            result['container_removed'] = cleanup_failure is None
        if cleanup_failure is not None:
            result['cleanup_failure'] = cleanup_failure
            result.setdefault('failure', cleanup_failure)
            log('009_CONTAINER_CLEANUP_FAILED ' + cleanup_failure)
        result['completed'] = scenario_passed and cleanup_failure is None
        result['owned_processes_stopped'] = all(p.poll() is not None for p in processes)
        (output / '009-results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        if scenario_passed and cleanup_failure is not None:
            raise RuntimeError(cleanup_failure)

    log('009_DIAGNOSTICS_COMPLETE performance_errors=' + str(result['performance_errors']))
```
