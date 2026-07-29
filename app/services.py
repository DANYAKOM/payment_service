import logging
import httpx
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import OperationModel, OperationEventModel
from app.schemas import OperationCreate, ReceiptCallback
from app.config import settings

# Настраиваем логирование, чтобы видеть события в терминале
logger = logging.getLogger("payment_service")


def _get_next_event_id(db: Session, operation_id: str) -> int:
    """
    Вспомогательная функция: находит максимальный event_id для операции
    и возвращает следующий по порядку (1, 2, 3...)
    """
    max_id = db.query(func.max(OperationEventModel.event_id)).filter(
        OperationEventModel.operation_id == operation_id
    ).scalar()
    return (max_id or 0) + 1


def create_operation(db: Session, data: OperationCreate) -> Tuple[Optional[OperationModel], bool]:
    """
    Создание новой операции (POST /operations)
    Возвращает пару: (объект_операции, флаг_создания)
    """
    # 1. Проверяем, существует ли операция с таким operationId
    existing = db.query(OperationModel).filter(
        OperationModel.operation_id == data.operationId
    ).first()
    
    if existing:
        # Операция уже есть — возвращаем существующую и False (не создана заново)
        return existing, False

    # 2. Создаем новую запись со статусом CREATED
    operation = OperationModel(
        operation_id=data.operationId,
        amount=data.amount,
        currency=data.currency,
        description=data.description,
        status="CREATED",
        provider_payment_id=None
    )
    db.add(operation)

    # 3. Фиксируем первое событие в истории (CREATED)
    event = OperationEventModel(
        operation_id=data.operationId,
        event_id=1,
        type="CREATED",
        from_status=None,
        to_status="CREATED",
        message="Operation created"
    )
    db.add(event)

    # 4. Сохраняем изменения одной транзакцией
    db.commit()
    db.refresh(operation)
    return operation, True


def submit_operation(db: Session, operation_id: str) -> Tuple[Optional[OperationModel], bool]:
    """
    Атомарная фиксация намерения отправки (POST /operations/{id}/submit)
    Возвращает: (операция, является_ли_это_первым_вызовом)
    """
    # with_for_update() блокирует строку в БД от параллельных запросов
    operation = db.query(OperationModel).filter(
        OperationModel.operation_id == operation_id
    ).with_for_update().first()

    if not operation:
        return None, False

    # Повторный submit для PROCESSING, COMPLETED или REJECTED не создает новое намерение
    if operation.status != "CREATED":
        return operation, False

    # Переводим операцию в статус PROCESSING
    old_status = operation.status
    operation.status = "PROCESSING"

    # Записываем переход статуса в историю
    next_event_id = _get_next_event_id(db, operation_id)
    event = OperationEventModel(
        operation_id=operation_id,
        event_id=next_event_id,
        type="PROCESSING",
        from_status=old_status,
        to_status="PROCESSING",
        message="Operation submission initiated"
    )
    db.add(event)

    db.commit()
    db.refresh(operation)
    return operation, True


async def send_to_provider(operation_id: str, db: Session):
    """
    Фоновый HTTP-вызов к эмулятору провайдера
    """
    operation = db.query(OperationModel).filter(
        OperationModel.operation_id == operation_id
    ).first()

    if not operation:
        return

    # Формируем заголовки и тело согласно контракту ТЗ
    headers = {
        "Idempotency-Key": operation.operation_id,
        "X-Correlation-ID": operation.operation_id,
        "Content-Type": "application/json"
    }
    payload = {
        "operationId": operation.operation_id,
        "amount": str(operation.amount),
        "currency": operation.currency
    }

    url = f"{settings.PROVIDER_URL}/payments"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json=payload, headers=headers)

            if response.status_code == 202:
                data = response.json()
                provider_payment_id = data.get("providerPaymentId")

                # Если квитанция еще не записала providerPaymentId, сохраняем его из ответа
                if provider_payment_id and not operation.provider_payment_id:
                    operation.provider_payment_id = provider_payment_id
                    db.commit()
            else:
                logger.warning(f"Провайдер вернул статус {response.status_code}")

    except Exception as e:
        logger.error(f"Ошибка сетевого соединения с провайдером: {e}")
        # При сетевом сбое операция остаётся в status='PROCESSING'


def process_receipt(db: Session, receipt: ReceiptCallback) -> Tuple[bool, str]:
    """
    Обработка асинхронной callback-квитанции (POST /receipts)
    """
    operation = db.query(OperationModel).filter(
        OperationModel.operation_id == receipt.operationId
    ).with_for_update().first()

    if not operation:
        return False, "Operation not found"

    # Проверка совпадения providerPaymentId
    if operation.provider_payment_id is not None:
        if operation.provider_payment_id != receipt.providerPaymentId:
            # Несовпадающий providerPaymentId вызывает конфликт (409)
            return False, "Conflict: Mismatched providerPaymentId"
    else:
        # Устанавливаем providerPaymentId из первой валидной квитанции
        operation.provider_payment_id = receipt.providerPaymentId

    # Если операция уже завершена (COMPLETED или REJECTED), повторные квитанции игнорируем
    if operation.status in ("COMPLETED", "REJECTED"):
        db.commit()
        return True, "Ignored: Operation already in final status"

    # Переводим операцию в финальный статус (COMPLETED или REJECTED)
    old_status = operation.status
    new_status = receipt.result
    operation.status = new_status

    # Фиксируем переход в истории
    next_event_id = _get_next_event_id(db, operation.operation_id)
    event = OperationEventModel(
        operation_id=operation.operation_id,
        event_id=next_event_id,
        type=new_status,
        from_status=old_status,
        to_status=new_status,
        message=receipt.message
    )
    db.add(event)

    db.commit()
    return True, ""