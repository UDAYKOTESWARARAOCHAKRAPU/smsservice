from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"email": "dev@example.com", "password": "a-long-password"}]}
    )


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"email": "dev@example.com", "password": "a-long-password"}]}
    )


class UserOut(BaseModel):
    id: str
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
