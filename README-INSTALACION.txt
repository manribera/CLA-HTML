CLA-HTML — BLOQUE 1
Login + usuarios + roles + sesión + menú + dashboard

1. COPIAR ARCHIVOS
Copie el contenido de esta carpeta dentro de la carpeta raíz CLA-HTML.
Permita combinar las carpetas backend y frontend y reemplazar los archivos del bloque base.

2. CREDENCIALES
En la raíz de CLA-HTML coloque el archivo de cuenta de servicio con el nombre:
credentials.json

No suba credentials.json a GitHub.

3. CONFIGURACIÓN
Copie .env.example como .env y complete GOOGLE_SHEET_ID.

4. ACTIVAR ENTORNO
PowerShell:
.\.venv\Scripts\Activate.ps1

5. INSTALAR DEPENDENCIAS
pip install -r requirements.txt

6. CARGAR VARIABLES DEL .env EN POWERSHELL
Este proyecto acepta variables de entorno. Para una prueba rápida ejecute:
$env:GOOGLE_SHEET_ID="ID_REAL_DEL_SHEET"
$env:GOOGLE_CREDENTIALS_FILE="credentials.json"
$env:SESSION_SECRET="UNA_CLAVE_LARGA_Y_PRIVADA"

7. EJECUTAR
python -m uvicorn backend.app:app --reload

8. ABRIR
http://127.0.0.1:8000

La hoja USUARIOS_CLA debe conservar estas columnas:
NOMBRE | CARGO | ACTIVO | ROL | CLAVE

Roles válidos:
ADMINISTRADOR
USUARIO

ACTIVO debe contener SI para permitir el acceso.
