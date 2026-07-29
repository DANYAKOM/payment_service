# Payment Service Microservice

Микросервис проведения платежных операций с поддержкой идемпотентности, фоновой отправки запросов провайдеру и обработки асинхронных квитанций (callbacks).

## Стек технологий

* **Язык:** Python 3.14
* **Фреймворк:** FastAPI
* **ORM:** SQLAlchemy
* **HTTP Клиент:** HTTPX
* **Контейнеризация:** Docker, Docker Compose

## Архитектура и особенности

* **Атомарность и защита от гонок:** Использование SQL-блокировок (`FOR UPDATE`) при смене статусов операций.
* **Идемпотентность:** Защита от дублирования операций при повторных вызовах `/operations` и `/operations/{id}/submit`.
* **Фоновая обработка:** Вызов внешнего провайдера выполняются асинхронно через `BackgroundTasks`, не блокируя клиентский ответ.
* **Аудиторский след:** Фиксация всех переходов статусов в таблице `operation_events` с монотонно возрастающим `event_id`.

## Эндпоинты API

* `GET /health` — проверка готовности сервиса.
* `POST /operations` — создание новой операции (возвращает `201 Created` или `409 Conflict`).
* `POST /operations/{id}/submit` — фиксация намерения отправки и запуск фонового вызова провайдера (`202 Accepted` / `200 OK`).
* `POST /receipts` — прием callback-квитанции от провайдера (`204 No Content`).
* `GET /operations/{id}` — получение текущего состояния операции.
* `GET /operations/{id}/events` — получение истории всех переходов статусов.

## Запуск проекта

Сборка и запуск сервиса вместе с эмулятором провайдера выполняется одной командой:

```bash
docker compose up --build

## 1. Создаём операцию
curl -X POST http://localhost:8080/operations \
  -H "Content-Type: application/json" \
  -d '{"operationId": "op-test-1", "amount": "500.00", "currency": "RUB", "description": "Тест"}'

## 2. Отправляем провайдеру
curl -X POST http://localhost:8080/operations/op-test-1/submit

## 3. Проверяем статус операции
curl http://localhost:8080/operations/op-test-1

## 4. Проверяем историю событий
curl http://localhost:8080/operations/op-test-1/events