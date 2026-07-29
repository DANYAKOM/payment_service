import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.database import engine, Base, SessionLocal
from app.models import OperationModel
from app.services import send_to_provider
from app.api.routes import router


def recover_processing_operations():
    """
    Продувание / Восстановление зависших операций при перезапуске (Crash Recovery).
    Находит все платежи со статусом PROCESSING и перезапускает их отправку провайдеру.
    """
    db = SessionLocal()
    try:
        pending_ops = db.query(OperationModel).filter(
            OperationModel.status == "PROCESSING"
        ).all()
        
        for op in pending_ops:
            # Создаем фоновую задачу для каждого подвисшего платежа
            asyncio.create_task(send_to_provider(op.operation_id, db))
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Действия при старте приложения:
    # 1. Автоматически создаем таблицы в базе данных (если их ещё нет)
    Base.metadata.create_all(bind=engine)
    
    # 2. Выполняем авто-восстановление зависших транзакций по ТЗ
    recover_processing_operations()
    
    yield  # В этой точке сервис работает и принимает запросы
    
    # Действия при остановке приложения (при необходимости)


# Инициализация FastAPI приложения с менеджером жизненного цикла
app = FastAPI(
    title="Payment Service",
    description="Отказоустойчивый сервис проведения платежей",
    lifespan=lifespan
)

# Подключаем наши HTTP-маршруты из app/api/routes.py
app.include_router(router)