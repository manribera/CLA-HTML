from fastapi import APIRouter, HTTPException, Request, status

from backend.models.auth import LoginRequest
from backend.services.auth_service import listar_usuarios_publicos, validar_login

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


@router.get("/usuarios")
def usuarios_activos():
    try:
        return {"usuarios": listar_usuarios_publicos()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/login")
def login(payload: LoginRequest, request: Request):
    try:
        usuario = validar_login(payload.nombre, payload.clave)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o clave incorrectos.",
        )

    request.session.clear()
    request.session["usuario"] = usuario
    return {"ok": True, "usuario": usuario}


@router.get("/me")
def me(request: Request):
    usuario = request.session.get("usuario")
    if not usuario:
        raise HTTPException(status_code=401, detail="Sesión no iniciada.")
    return {"usuario": usuario}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}
