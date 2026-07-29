from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status, Response
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db, SessionLocal
from app.schemas import (
    OperationCreate, 
    OperationResponse, 
    ReceiptCallback, 
    EventResponse
)
from app.models import OperationModel, OperationEventModel
from app.services import (
    create_operation, 
    submit_operation, 
    send_to_provider, 
    process_receipt
)

# Создаем маршрутизатор API
router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK)
def health_check():
    """Проверка готовности сервиса (GET /health)"""
    return {"status": "OK"}


@router.post(
    "/operations", 
    response_model=OperationResponse, 
    status_code=status.HTTP_201_CREATED
)
def create_op(data: OperationCreate, db: Session = Depends(get_db)):
    """Создание операции (POST /operations)"""
    operation, created = create_operation(db, data)
    if not created:
        # Повторное создание того же operationId возвращает 409 Conflict
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Operation with this operationId already exists"
        )
    return operation


async def _run_send_to_provider(operation_id: str):
    """
    Вспомогательная асинхронная задача для фона.
    Создает собственную сессию БД, чтобы не использовать закрытую сессию запроса.
    """
    db = SessionLocal()
    try:
        await send_to_provider(operation_id, db)
    finally:
        db.close()


@router.post("/operations/{id}/submit", response_model=OperationResponse)
def submit_op(
    id: str, 
    response: Response, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db)
):
    """Запланировать отправку (POST /operations/{id}/submit)"""
    operation, is_first_submit = submit_operation(db, id)
    if not operation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Operation not found"
        )

    if is_first_submit:
        # Первый submit возвращает 202 Accepted и запускает отправку в фоновом режиме
        response.status_code = status.HTTP_202_ACCEPTED
        background_tasks.add_task(_run_send_to_provider, id)
    else:
        # Повторный submit возвращает 200 OK
        response.status_code = status.HTTP_200_OK

    return operation


@router.post("/receipts", status_code=status.HTTP_204_NO_CONTENT)
def handle_receipt(receipt: ReceiptCallback, db: Session = Depends(get_db)):
    """Принять callback-квитанцию (POST /receipts)"""
    success, message = process_receipt(db, receipt)
    if not success:
        if "not found" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, 
                detail=message
            )
        if "conflict" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, 
                detail=message
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail=message
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/operations/{id}", response_model=OperationResponse)
def get_operation(id: str, db: Session = Depends(get_db)):
    """Получить текущее состояние операции (GET /operations/{id})"""
    operation = db.query(OperationModel).filter(
        OperationModel.operation_id == id
    ).first()
    if not operation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Operation not found"
        )
    return operation


@router.get("/operations/{id}/events", response_model=List[EventResponse])
def get_operation_events(id: str, db: Session = Depends(get_db)):
    """Получить историю переходов (GET /operations/{id}/events)"""
    operation = db.query(OperationModel).filter(
        OperationModel.operation_id == id
    ).first()
    if not operation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Operation not found"
        )

    events = db.query(OperationEventModel).filter(
        OperationEventModel.operation_id == id
    ).order_by(OperationEventModel.event_id.asc()).all()
    
    return events