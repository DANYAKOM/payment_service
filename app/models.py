from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.database import Base


class OperationModel(Base):
    __tablename__ = "operations"

    operation_id = Column(String, primary_key=True, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String, default="RUB", nullable=False)
    description = Column(String, nullable=True)
    status = Column(String, nullable=False, default="CREATED")
    provider_payment_id = Column(String, nullable=True)

    # Прослойка для Pydantic schema (camelCase)
    @property
    def operationId(self):
        return self.operation_id

    @property
    def providerPaymentId(self):
        return self.provider_payment_id


class OperationEventModel(Base):
    __tablename__ = "operation_events"

    # Составной первичный ключ (operation_id + event_id).
    # Это позволяет нумеровать event_id как 1, 2, 3... отдельно для каждой операции.
    operation_id = Column(
        String, ForeignKey("operations.operation_id"), primary_key=True
    )
    event_id = Column(Integer, primary_key=True)

    type = Column(String, nullable=False)
    from_status = Column(String, nullable=True)
    to_status = Column(String, nullable=False)
    message = Column(String, nullable=True)
    occurred_at = Column(DateTime, server_default=func.now(), nullable=False)

    # Прослойка для Pydantic schema (camelCase)
    @property
    def operationId(self):
        return self.operation_id

    @property
    def eventId(self):
        return self.event_id

    @property
    def fromStatus(self):
        return self.from_status

    @property
    def toStatus(self):
        return self.to_status

    @property
    def occurredAt(self):
        return self.occurred_at