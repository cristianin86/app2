
import os
import re
import pandas as pd
import numpy as np
import streamlit as st

# --- OCR (opcional) ---
try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except Exception:
    OCR_AVAILABLE = False

# --- OpenAI SDK v1 (recomendado) ---
try:
    from openai import OpenAI
    OPENAI_SDK_V1 = True
except Exception:
    OPENAI_SDK_V1 = False

st.set_page_config(page_title="📊 Chat con tu Excel", layout="wide")
st.title("📊 Chat con tu Excel (por tienda y SKU)")
st.caption("Sube un Excel, filtra (opcional) por tienda/SKU y haz preguntas en lenguaje natural. No se mostrará la tabla.")

# ---------- Utils ----------
@st.cache_data(show_spinner=False)
def load_excel(file_bytes_or_path, nrows=None):
    return pd.read_excel(file_bytes_or_path, engine="openpyxl", nrows=nrows)

def normalize_columns(df: pd.DataFrame):
    df.columns = [re.sub(r"\s+", " ", str(c)).strip() for c in df.columns]
    return df

def extract_sku_candidates(text: str):
    return re.findall(r"\b\d{5,16}\b", text or "")

def pick_best_sku(candidates, df):
    if not candidates:
        return None
    skus = set(df["SKU"].astype(str).unique()) if "SKU" in df.columns else set()
    for c in candidates:
        if c in skus:
            return c
    return candidates[0] if candidates else None

def get_openai_client():
    api_key = st.secrets.get("OPENAI_API_KEY") if hasattr(st, "secrets") else None
    if not api_key:
        api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None, "No encuentro OPENAI_API_KEY en Secrets ni en variables de entorno."
    try:
        client = OpenAI(api_key=api_key) if OPENAI_SDK_V1 else None
        return client, None
    except Exception as e:
        return None, f"Error iniciando OpenAI: {e}"

def build_context(df_ctx: pd.DataFrame, tienda_lbl: str, sku_val: str | None):
    # Construir un contexto compacto: esquema + muestra limitada
    num_cols = df_ctx.select_dtypes(include=[np.number]).columns.tolist()
    non_num_cols = [c for c in df_ctx.columns if c not in num_cols]
    schema = {
        "columnas": list(df_ctx.columns)[:80],
        "numericas": num_cols[:40],
        "texto": non_num_cols[:40],
        "filas_total_post_filtro": int(len(df_ctx)),
        "muestra_enviada": min(len(df_ctx), 20),
    }
    sample = df_ctx.head(20).to_dict(orient="records")
    return {
        "tienda": tienda_lbl,
        "sku": sku_val,
        "schema": schema,
        "sample": sample,
    }

# ---------- Sidebar ----------
with st.sidebar:
    st.header("⚙️ Configuración")
    st.markdown("- Requiere **OPENAI_API_KEY** en *Secrets* o variable de entorno.")
    st.markdown("- **OCR** (cámara) requiere `pytesseract` + `tesseract-ocr` en el hosting.")
    debug = st.checkbox("Modo debug (resume filas post-filtro)", value=False)

# ---------- Input de Excel ----------
uploaded = st.file_uploader("Sube tu archivo Excel (.xlsx)", type=["xlsx"])
if uploaded is None:
    st.info("Sube un Excel para comenzar.")
    st.stop()

try:
    df = load_excel(uploaded)
except Exception as e:
    st.error(f"Error leyendo el Excel: {e}")
    st.stop()

df = normalize_columns(df)
required_cols = ["Tienda", "Nombre Tienda", "SKU"]
missing = [c for c in required_cols if c not in df.columns]
if missing:
    st.error(f"Faltan columnas requeridas: {missing}\nColumnas disponibles: {list(df.columns)}")
    st.stop()

# Tipos
df["SKU"] = df["SKU"].astype(str)

# ---------- Filtros opcionales ----------
col1, col2, col3 = st.columns([1,1,1])

with col1:
    tiendas_df = (
        df[["Tienda", "Nombre Tienda"]]
        .dropna()
        .drop_duplicates()
        .sort_values(by=["Nombre Tienda", "Tienda"])
    )
    tienda_labels = ["(Todas)"] + [f'{row["Nombre Tienda"]} ({row["Tienda"]})' for _, row in tiendas_df.iterrows()]
    tienda_map = {label: row["Tienda"] for label, (_, row) in zip(tienda_labels[1:], tiendas_df.iterrows())}
    tienda_sel_label = st.selectbox("Tienda (opcional)", tienda_labels, index=0)
    tienda_sel = tienda_map.get(tienda_sel_label, None)

with col2:
    sku_manual = st.text_input("SKU (opcional)", placeholder="Ingresa el SKU exacto o parcial")

with col3:
    detected_sku = None
    if OCR_AVAILABLE:
        photo = st.camera_input("📸 Leer SKU desde la cámara (opcional)")
        if photo is not None:
            try:
                image = Image.open(photo)
                text = pytesseract.image_to_string(image)
                cands = extract_sku_candidates(text)
                detected_sku = pick_best_sku(cands, df)
                if detected_sku:
                    st.success(f"SKU detectado: {detected_sku}")
                else:
                    st.warning("No se detectó un SKU claro en la foto.")
            except Exception as e:
                st.warning(f"OCR no disponible o falló: {e}")
    else:
        st.caption("OCR no disponible (instala pytesseract/tesseract-ocr).")

# Consolidar SKU final
sku_final = (sku_manual or "").strip()
if not sku_final and detected_sku:
    sku_final = detected_sku

# ---------- Aplicar filtros (sin mostrar tabla) ----------
df_filtrado = df.copy()
if tienda_sel:
    df_filtrado = df_filtrado[df_filtrado["Tienda"] == tienda_sel]
if sku_final:
    exact_mask = df_filtrado["SKU"] == sku_final
    if not exact_mask.any():
        df_filtrado = df_filtrado[df_filtrado["SKU"].str.contains(re.escape(sku_final), na=False)]
    else:
        df_filtrado = df_filtrado[exact_mask]

# Resumen solo textual
st.subheader("🎛️ Filtros activos")
tienda_txt = tienda_sel_label if tienda_sel else "(Todas)"
sku_txt = sku_final if sku_final else "(ninguno)"
st.write(f"**Tienda:** {tienda_txt} | **SKU:** {sku_txt}")
if debug:
    st.caption(f"[debug] filas post-filtro: {len(df_filtrado):,}")

# ---------- Pregunta ----------
st.divider()
st.subheader("💬 Pregunta")
question = st.text_area(
    "Escribe tu pregunta sobre estos datos",
    height=90,
    placeholder="Ej: ¿Cuál fue la 'Venta semana actual' del SKU en esta tienda?",
)

if st.button("🧠 Responder", disabled=not question or df_filtrado.empty):
    with st.spinner("Consultando al modelo..."):
        payload = build_context(df_filtrado, tienda_txt, sku_final or None)
        system = (
            "Eres un analista de datos retail. Responde con precisión usando SOLO los datos del contexto. "
            "Si la pregunta no puede responderse con las columnas/filas proporcionadas, explica exactamente qué falta. "
            "Cuando cites valores, indica la columna fuente."
        )
        user_msg = f"Contexto de datos (JSON compactado): {payload}\n\nPregunta: {question}"

        client, err = get_openai_client()
        if err:
            st.error(err)
        elif client is None:
            st.error("No se pudo iniciar el cliente de OpenAI.")
        else:
            try:
                chat = client.chat.completions.create(
                    model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user_msg},
                    ],
                    temperature=0.2,
                )
                answer = chat.choices[0].message.content
                st.success("Respuesta:")
                st.write(answer)
            except Exception as e:
                st.error(f"Falló la llamada al modelo: {e}")
