# 📊 Chat con tu Excel (por tienda y SKU)

App en **Streamlit** para:
- Subir un Excel.
- Filtrar **opcionalmente** por `Tienda` y/o `SKU` (manual o por cámara con OCR).
- Hacer preguntas en **lenguaje natural** y obtener respuestas basadas SOLO en los datos filtrados.

## 🚀 Deploy en Streamlit Cloud
1. Sube estos archivos a un repo en GitHub.
2. En Streamlit Cloud, crea una app apuntando a `streamlit_app.py`.
3. En **Secrets**, agrega:
```
OPENAI_API_KEY = "tu_api_key"
OPENAI_MODEL = "gpt-4o-mini"
```
4. (Opcional) Mantén `packages.txt` con `tesseract-ocr` para habilitar OCR.

## 🛠 Requisitos de datos
Columnas mínimas en el Excel:
- `Tienda`
- `Nombre Tienda`
- `SKU`

> Recomendado incluir columnas como: `Stock Tienda`, `Venta semana actual`, `Instock`, `FCST`, etc.

## 🧩 Uso
1. Sube tu Excel.
2. Elige tienda y/o ingresa el SKU (o usa la cámara).
3. Escribe tu pregunta y pulsa **Responder**. La app **no** muestra la tabla, solo un resumen de filtros.

