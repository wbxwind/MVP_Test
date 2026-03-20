# MVP_Test

Mini app Flask para construir un CV dinámico desde un chat con IA.

## Requisitos
- Python 3.10+

## Instalación
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Ejecutar
```bash
python app.py
```

La app queda en `http://127.0.0.1:5000`.

## Persistencia del frontend
- Historial del chat: `localStorage['miCoach_CHAT_MESSAGES']`
- CV generado: `localStorage['miCoach_CV']`

Al recargar, el chat se rehidrata y la conversación continúa con el contexto guardado.


<!-- test -->
