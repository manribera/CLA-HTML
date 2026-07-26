CLA-HTML - BASE DE MIGRACIÓN

1. Copie el contenido del ZIP dentro de la carpeta raíz CLA-HTML.
2. Permita reemplazar los archivos existentes.
3. Active el entorno virtual:
   .\.venv\Scripts\Activate.ps1
4. Ejecute:
   python -m uvicorn backend.app:app --reload
5. Abra:
   http://127.0.0.1:8000

Esta base solo crea el esqueleto visual y la navegación.
No modifica la lógica funcional validada de SIGESS.
