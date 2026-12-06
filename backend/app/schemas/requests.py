import re

from pydantic import BaseModel, EmailStr, Field, field_validator


class ApplicationCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    phone: str

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{0,79}", cleaned):
            raise ValueError("Use letters, spaces, apostrophes, or hyphens.")
        return cleaned


class ApplicantRegister(ApplicationCreate):
    country_code: str = "+91"
    password: str = Field(min_length=8, max_length=200)

    @field_validator("country_code")
    @classmethod
    def clean_country_code(cls, value: str) -> str:
        code = value.strip()
        if not code.startswith("+"):
            code = f"+{code}"
        if not re.fullmatch(r"\+\d{1,4}", code):
            raise ValueError("Choose a country code.")
        return code


class ApplicantLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class OtpRequest(BaseModel):
    phone: str


class OtpVerify(BaseModel):
    phone: str
    code: str


class AdminLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class ReviewDecision(BaseModel):
    decision: str
    comment: str = ""
