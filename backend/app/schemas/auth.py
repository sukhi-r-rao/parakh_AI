"""Sign-up and sign-in requests and replies."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]


class NewAccount(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=128)


class Credentials(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class AccountDeletion(BaseModel):
    """Deleting an account asks for the password again."""

    password: str = Field(min_length=1, max_length=128)


class Session(BaseModel):
    """The access token lives for 15 minutes. The refresh token is an HttpOnly cookie."""

    access_token: str
    email: str
    role: str
