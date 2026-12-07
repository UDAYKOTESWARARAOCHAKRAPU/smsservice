from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UtcDatetime
from app.validation.template import count_variables


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    pe_id: str = Field(max_length=64, description="Principal Entity ID: 10 to 30 digits")
    header: str = Field(
        max_length=16, description="Sender ID: 6 letters, or 6 digits for promotional"
    )
    dlt_template_id: str = Field(max_length=64, description="DLT template ID: 10 to 30 digits")
    category: str = Field(
        description="transactional, service_implicit, service_explicit or promotional"
    )
    content: str = Field(
        max_length=2000, description="Approved text. Write each variable as {#var#}."
    )
    is_active: bool = True

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "Login OTP",
                    "pe_id": "1101234567890123456",
                    "header": "ABCDEF",
                    "dlt_template_id": "1107160000000000001",
                    "category": "transactional",
                    "content": "Your OTP is {#var#}. Valid for {#var#} min.",
                    "is_active": True,
                }
            ]
        }
    )


class TemplateOut(BaseModel):
    id: str
    name: str
    pe_id: str
    header: str
    dlt_template_id: str
    category: str
    content: str
    is_active: bool
    variable_count: int
    created_at: UtcDatetime
    updated_at: UtcDatetime


def template_out(doc: dict) -> TemplateOut:
    fields = ("name", "pe_id", "header", "dlt_template_id", "category", "content",
              "is_active", "created_at", "updated_at")
    return TemplateOut(
        id=doc["_id"], variable_count=count_variables(doc["content"]), **{f: doc[f] for f in fields}
    )
