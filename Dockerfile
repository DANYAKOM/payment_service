FROM python:3.14-slim

WORKDIR /app

# Копируем файл зависимостей и устанавливаем их
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь код проекта
COPY . .

# Создаем папку для сохранения базы данных
RUN mkdir -p /data

EXPOSE 8080

# Запуск приложения через Uvicorn на порту 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]