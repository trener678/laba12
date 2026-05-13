# Система управления библиотекой

Лабораторная работа: вариант 2, предметная область "Система управления библиотекой".

Студент: Ваняев Дмитрий Александрович  
Группа: 221331  
Уровень сложности: повышенный

## Функциональность

- Регистрация, логин и JWT-аутентификация.
- Роли `admin`, `librarian`, `reader`; первый зарегистрированный пользователь становится администратором.
- CRUD и поиск для основной сущности `Book`.
- Связанные сущности: `Author`, `Category`, `Reader`, `Loan`, `Fine`.
- Выдача и возврат книг с учётом доступных экземпляров.
- Автоматическое начисление штрафа за просрочку.
- Отчёт `/api/reports/summary` по книгам, читателям, активным выдачам и штрафам.
- Веб-интерфейс на `/` и OpenAPI-документация на `/docs`.
- GitHub Actions workflow для тестов, coverage.py и AI-комментария в Pull Request.

## Запуск

```bash
uv sync --extra dev
uv run uvicorn library_app.main:app --reload
```

Открыть приложение: http://127.0.0.1:8000

## Тесты и покрытие

```bash
uv run coverage run -m pytest
uv run coverage report
```

Целевой порог покрытия задан в `pyproject.toml`: не менее 90%.

## Отчётные материалы

- [Промпты и результаты](docs/prompts.md)
- [Code review сгенерированного кода](docs/code_review.md)
- [Промпты для генерации unit-тестов](docs/test_generation_prompts.md)
- [Описание CI/CD интеграции ИИ](docs/ci_ai_review.md)

## OpenAI в CI/CD

Workflow `.github/workflows/pr-ai-review.yml` запускается на Pull Request, выполняет тесты и публикует AI-комментарий. Если секрет `OPENAI_API_KEY` не задан, используется локальный fallback-комментарий, чтобы workflow оставался рабочим. Для OpenAI используется Responses API `POST /v1/responses`, что соответствует официальной документации OpenAI.
