from datetime import date
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict

class LineItem(BaseModel):
    model_config = ConfigDict(extra='forbid', validate_default=True)
    description: str = Field(min_length=1, max_length=2000)
    quantity: Decimal = Field(default=1, gt=0, max_digits=14, decimal_places=4)
    unit_price: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=4)
    amount: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=4)

class Invoice(BaseModel):
    model_config = ConfigDict(extra='forbid', validate_default=True)
    vendor: str = Field(default='', max_length=500)
    invoice_number: str = Field(default='', max_length=200)
    invoice_date: date | None = None
    currency: str = Field(default='GBP', pattern=r'^[A-Z]{3}$')
    subtotal: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=4)
    tax: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=4)
    total: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=4)
    notes: str = Field(default='', max_length=10000)
    items: list[LineItem] = Field(default_factory=list, max_length=1000)
