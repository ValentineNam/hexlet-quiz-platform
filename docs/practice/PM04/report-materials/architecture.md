# Архитектура и эксплуатационные сценарии

```mermaid
flowchart LR
  UI[React: редактор и просмотр] --> Vite[Vite: локальный proxy]
  Vite --> API[NestJS: маршруты квизов]
  API --> Prisma[Prisma]
  Prisma --> PG[PostgreSQL]
  H[GET /health] --> L[Liveness API]
  R[GET /ready] --> P[Общая проверка БД]
  P --> Prisma
```

/health проверяет жизнеспособность процесса. /ready доступен при включённом API квизов и проверяет PostgreSQL. Схема отражает сценарий локальной эксплуатации. [Руководство](../../../operations.md).

```mermaid
sequenceDiagram
  participant A as Первый GET /ready
  participant B as Повторный GET /ready
  participant S as ReadinessService
  participant DB as PostgreSQL
  A->>S: Начать проверку
  S->>DB: SELECT 1 в короткой транзакции
  B->>S: Использовать общий результат
  alt БД ответила до дедлайна
    DB-->>S: Результат
    S-->>A: 200 при успехе, 503 при ошибке
    S-->>B: Тот же результат
  else Сработал дедлайн 1500 мс
    S-->>A: 503
    S-->>B: 503
    Note over S,DB: Поздние проверки получают 503<br/>до фактического завершения операции
  end
```

На SIGTERM и SIGINT NestJS запускает штатные обработчики. Watchdog ограничивает ожидание пятью секундами и завершает процесс с кодом 1 при зависании. Для браузерного стенда отдельный Python-supervisor ограничивает вызов Chrome и очищает собственную группу процессов. [Результаты watchdog](../evidence/008a-memory-shutdown.md), [проверка очистки Chrome](../evidence/009-audit-fix-chrome-timeout.json).
