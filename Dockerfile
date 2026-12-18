FROM python:3.12-slim

# Отключаем создание .pyc-файлов и буферизацию логов (чтобы логи сразу шли в Docker)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Сначала копируем только список зависимостей, чтобы Docker кэшировал установку библиотек
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем остальной код приложения
COPY . .

# При запуске контейнера сначала накатываем свежие миграции, затем запускаем сервер
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
