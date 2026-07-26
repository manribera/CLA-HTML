from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    clave: str = Field(min_length=1, max_length=200)


class UsuarioPublico(BaseModel):
    nombre: str
    cargo: str = ""
    rol: str
