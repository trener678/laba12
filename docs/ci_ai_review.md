# Интеграция ИИ В CI/CD

Workflow: `.github/workflows/pr-ai-review.yml`.

Событие запуска: `pull_request` с типами `opened`, `synchronize`, `reopened`.

Что делает workflow:

1. Устанавливает зависимости через `uv`.
2. Запускает `coverage run -m pytest`.
3. Печатает `coverage report` и применяет порог 90%.
4. Генерирует комментарий по diff через `scripts/ai_pr_summary.py`.
5. Публикует комментарий в Pull Request через `actions/github-script`.

Для OpenAI используется официальный endpoint Responses API `POST https://api.openai.com/v1/responses`. Нужный секрет репозитория: `OPENAI_API_KEY`. Дополнительно можно задать repository variable `OPENAI_MODEL`; по умолчанию используется `gpt-4o-mini`.

Если ключ не задан, workflow не падает, а публикует fallback-комментарий со списком изменённых файлов и базовым checklist. Это нужно, чтобы CI оставался рабочим в учебном репозитории без секретов.

Скриншот комментария необходимо приложить после первого Pull Request, потому что GitHub Actions создаёт его уже на стороне GitHub.
