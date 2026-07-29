from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from decimal import Decimal

# -------------------------------------------------------------------
# 1. Схемы для создания и получения операций (/operations)
# -------------------------------------------------------------------

class OperationCreate(BaseModel):
    """Схема входящего запроса на создание операции (POST /operations)"""
    operationId: str = Field(..., description="Уникальный идентификатор операции") #
    amount: Decimal = Field(..., gt=0, decimal_places=2, description="Положительная сумма платежа") #
    currency: str = Field(default="RUB", description="Валюта платежа") 
    description: Optional[str] = Field(None, description="Описание платежа") 


class OperationResponse(BaseModel):
    """Схема исходящего ответа с текущим состоянием операции"""
    operationId: str 
    amount: Decimal 
    currency: str 
    description: Optional[str] = None 
    status: str # CREATED, PROCESSING, COMPLETED, REJECTED
    providerPaymentId: Optional[str] = None 

    class Config:
        from_attributes = True # Разрешает Pydantic читать данные напрямую из ORM-моделей SQLAlchemy


# -------------------------------------------------------------------
# 2. Схема для приёма Callback-квитанции от провайдера (/receipts)
# -------------------------------------------------------------------

class ReceiptCallback(BaseModel):
    """Схема входящей квитанции от provider-simulator"""
    providerPaymentId: str 
    operationId: str 
    result: str # COMPLETED или REJECTED
    message: str 
    occurredAt: datetime 


# -------------------------------------------------------------------
# 3. Схема для истории событий операции (/operations/{id}/events)
# -------------------------------------------------------------------

class EventResponse(BaseModel):
    """Схема элемента истории изменений состояний"""
    eventId: int 
    type: str 
    fromStatus: Optional[str] = None 
    toStatus: str 
    message: str 
    occurredAt: datetime 

    class Config:
        from_attributes = True