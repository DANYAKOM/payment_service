import os

class Settings:
    # URL подключения к базе данных PostgreSQL (по умолчанию локальная БД для тестов)
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql://postgres:postgres@db:5432/payment_db"
    )
    # Адрес внешнего эмулятора провайдера из ТЗ
    PROVIDER_URL: str = os.getenv(
        "PROVIDER_URL", 
        "http://provider-simulator:8081"
    )

settings = Settings()