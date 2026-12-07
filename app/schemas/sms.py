from pydantic import BaseModel, ConfigDict, Field, model_validator


class SendRequest(BaseModel):
    to: str = Field(max_length=32, description="Indian mobile number, e.g. 9876543210 or +919876543210")
    template_id: str = Field(max_length=64, description="The DLT template ID of one of your templates")
    variables: list[str] | None = Field(
        default=None, max_length=50, description="Values for each {#var#}, in order"
    )
    message: str | None = Field(
        default=None, max_length=2000, description="The finished text, checked against the template"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"to": "9876543210", "template_id": "1107160000000000001", "variables": ["4821", "5"]},
                {
                    "to": "9876543210",
                    "template_id": "1107160000000000001",
                    "message": "Your OTP is 4821. Valid for 5 min.",
                },
            ]
        }
    )

    @model_validator(mode="after")
    def _exactly_one_body(self):
        if (self.variables is None) == (self.message is None):
            raise ValueError("Send exactly one of 'variables' or 'message'.")
        return self
