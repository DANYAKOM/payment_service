from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

# Создаем движок подключения к PostgreSQL
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)

# Фабрика сессий для выполнения SQL-транзакций
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Базовый класс для объявления ORM-моделей
Base = declarative_base()

# Вспомогательная функция (Dependency) для получения сессии БД в API-маршрутах
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()