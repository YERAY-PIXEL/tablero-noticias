import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import time

st.set_page_config(page_title="Monitor Global de Noticias", layout="wide")

# Paleta oficial del curso
GRIS_CONTEXTO = "#B9C3D1"
AZUL_DESTACADO = "#1C4C9A"
PALETA_CATEGORIAS = {
    "Technology": "#1C4C9A",
    "Business": "#E69F00",
    "Sports": "#56B4E9",
    "Science": "#009E73",
    "Health": "#0072B2"
}

# 1. Verificación segura del token
if "mi_token" not in st.secrets or not st.secrets["mi_token"] or st.secrets["mi_token"] == "AQUI_VA_TU_TOKEN":
    st.error("⚠️ No se encontró el token de la API. Configura 'mi_token' en .streamlit/secrets.toml o en Streamlit Cloud.")
    st.stop()

API_KEY = st.secrets["mi_token"]

# 2. Consulta con caché (5 categorías x 5 páginas = 25 peticiones máx, dentro del límite gratuito)
@st.cache_data(ttl=7200)
def obtener_noticias(api_key):
    url = "https://newsdata.io/api/1/latest"
    categorias = ["technology", "business", "sports", "science", "health"]
    registros = []
    
    for cat in categorias:
        next_page = None
        for _ in range(5):
            params = {
                "apikey": api_key,
                "language": "es,en",
                "category": cat
            }
            if next_page:
                params["page"] = next_page
            
            try:
                resp = requests.get(url, params=params, timeout=15)
                if resp.status_code == 429:
                    # Si alcanza el límite por minuto, usa lo que ya alcanzó a descargar
                    break
                if resp.status_code != 200:
                    return None, f"Error de la API (Código {resp.status_code}): {resp.text}"
                
                data = resp.json()
                resultados = data.get("results", [])
                
                for art in resultados:
                    titulo = (art.get("title") or "").strip()
                    desc = (art.get("description") or "").strip()
                    fecha = art.get("pubDate")
                    fuente = art.get("source_name") or art.get("source_id") or "Desconocida"
                    
                    if titulo and fecha:
                        registros.append({
                            "titulo": titulo,
                            "categoria": cat.capitalize(),
                            "fuente": fuente,
                            "fecha": fecha,
                            "longitud_titulo": len(titulo),
                            "palabras_resumen": len(desc.split()) if desc else 0
                        })
                
                next_page = data.get("nextPage")
                if not next_page:
                    break
                time.sleep(0.2)
            except Exception as e:
                return None, f"Error de conexión con la API: {str(e)}"
                
    df = pd.DataFrame(registros)
    if not df.empty:
        df = df.drop_duplicates(subset=["titulo", "categoria"]).copy()
        df["fecha_dt"] = pd.to_datetime(df["fecha"], errors="coerce")
        df = df.dropna(subset=["fecha_dt"])
        df["hora"] = df["fecha_dt"].dt.floor("h")
        
    return df, None

with st.spinner("Cargando noticias en tiempo real..."):
    df_raw, error_api = obtener_noticias(API_KEY)

if error_api:
    st.error(f"❌ {error_api}")
    st.stop()

if df_raw is None or df_raw.empty:
    st.warning("⚠️ La API alcanzó su límite temporal de consultas o no devolvió registros. Intenta recargar en unos minutos.")
    st.stop()

# 3. Controles reales en la barra lateral
st.sidebar.header("Filtros de análisis")

categorias_disponibles = sorted(df_raw["categoria"].unique().tolist())
categorias_sel = st.sidebar.multiselect(
    "Categorías temáticas",
    options=categorias_disponibles,
    default=categorias_disponibles
)

min_caracteres = st.sidebar.slider(
    "Longitud mínima del titular (caracteres)",
    min_value=int(df_raw["longitud_titulo"].min()),
    max_value=int(df_raw["longitud_titulo"].max()),
    value=int(df_raw["longitud_titulo"].min())
)

df_filtrado = df_raw[
    (df_raw["categoria"].isin(categorias_sel)) &
    (df_raw["longitud_titulo"] >= min_caracteres)
]

if df_filtrado.empty:
    st.warning("⚠️ No hay noticias que coincidan con los filtros seleccionados. Ajusta los controles de la barra lateral.")
    st.stop()

# Encabezado principal
st.title("Monitor de Cobertura Informativa Global")
st.caption(f"Base limpia total: {len(df_raw)} registros | Mostrando: {len(df_filtrado)} noticias filtradas")

# 4. Indicadores superiores (st.metric)
col1, col2, col3 = st.columns(3)
col1.metric("Noticias analizadas", f"{len(df_filtrado):,}")
col2.metric("Longitud promedio de titular", f"{df_filtrado['longitud_titulo'].mean():.1f} caracteres")
col3.metric("Extensión promedio de resumen", f"{df_filtrado['palabras_resumen'].mean():.1f} palabras")

st.divider()

# 5. Cuatro gráficas (Comparación, Distribución, Relación, Evolución)
fila1_col1, fila1_col2 = st.columns(2)

# Gráfica 1: Comparación
with fila1_col1:
    conteo_cat = df_filtrado["categoria"].value_counts().reset_index()
    conteo_cat.columns = ["categoria", "total"]
    cat_lider = conteo_cat.iloc[0]["categoria"]
    
    conteo_cat["color"] = conteo_cat["categoria"].apply(
        lambda c: AZUL_DESTACADO if c == cat_lider else GRIS_CONTEXTO
    )
    
    fig_comp = px.bar(
        conteo_cat,
        x="total",
        y="categoria",
        orientation="h",
        title=f"{cat_lider} lidera el volumen informativo en el periodo analizado",
        labels={"total": "Cantidad de artículos (noticias)", "categoria": "Categoría temática"}
    )
    fig_comp.update_traces(marker_color=conteo_cat["color"], showlegend=False)
    fig_comp.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig_comp, use_container_width=True)

# Gráfica 2: Distribución
with fila1_col2:
    mediana_tit = df_filtrado["longitud_titulo"].median()
    fig_dist = px.histogram(
        df_filtrado,
        x="longitud_titulo",
        nbins=20,
        title=f"La mitad de los titulares se concentra alrededor de {mediana_tit:.0f} caracteres",
        labels={"longitud_titulo": "Longitud del titular (caracteres)", "count": "Frecuencia (noticias)"},
        color_discrete_sequence=[AZUL_DESTACADO]
    )
    fig_dist.update_yaxes(title_text="Frecuencia (noticias)")
    fig_dist.update_layout(showlegend=False, bargap=0.08)
    st.plotly_chart(fig_dist, use_container_width=True)

fila2_col1, fila2_col2 = st.columns(2)

# Gráfica 3: Relación
with fila2_col1:
    fig_rel = px.scatter(
        df_filtrado,
        x="longitud_titulo",
        y="palabras_resumen",
        color="categoria",
        color_discrete_map=PALETA_CATEGORIAS,
        title="Titulares más largos no garantizan resúmenes con mayor cantidad de palabras",
        labels={
            "longitud_titulo": "Longitud del titular (caracteres)",
            "palabras_resumen": "Extensión del resumen (palabras)",
            "categoria": "Categoría"
        },
        opacity=0.8
    )
    st.plotly_chart(fig_rel, use_container_width=True)

# Gráfica 4: Evolución
with fila2_col2:
    evolucion = df_filtrado.groupby("hora").size().reset_index(name="noticias")
    fig_evol = px.line(
        evolucion,
        x="hora",
        y="noticias",
        markers=True,
        title="El flujo de publicaciones presenta picos concentrados en horas específicas",
        labels={"hora": "Fecha y hora de publicación (UTC)", "noticias": "Volumen publicado (noticias)"},
        color_discrete_sequence=[AZUL_DESTACADO]
    )
    fig_evol.update_layout(showlegend=False)
    st.plotly_chart(fig_evol, use_container_width=True)