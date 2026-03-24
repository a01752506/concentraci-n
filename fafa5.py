import streamlit as st
import sqlite3
import pandas as pd
import os
import re
import json
import unicodedata
import random
from datetime import datetime
from fractions import Fraction
from collections import defaultdict
from dotenv import load_dotenv
from pyngrok import ngrok
import fitz

# ==================== CARGAR VARIABLES ====================
load_dotenv()

NGROK_AUTHTOKEN = os.getenv("NGROK_AUTHTOKEN")
NGROK_DOMAIN = os.getenv("NGROK_DOMAIN")
PUBLIC_ACCESS_PASSWORD = os.getenv("PUBLIC_ACCESS_PASSWORD", "")
DEVELOPER_PASSWORD = os.getenv("DEVELOPER_PASSWORD", "")

# ==================== CONFIG ====================
DB_NAME = "mealprep.db"
PDF_FOLDER = "pdfs"

st.set_page_config(
    page_title="Meal Prep Planner - Fátima",
    page_icon="🥗",
    layout="wide"
)

# ==================== ESTILO AESTHETIC ====================
st.markdown(
    """
    <style>
    :root {
        --bg: #F6F5F2;
        --card: #FFFFFF;
        --border: #E8E6E1;
        --text: #1F1F1C;
        --muted: #6B6B66;
        --accent: #D9D6CF;
        --accent-dark: #C8C3B8;
        --soft: #F1EFEA;
        --success: #EEF3EC;
    }

    .stApp {
        background-color: var(--bg);
        color: var(--text);
    }

    section[data-testid="stSidebar"] {
        background: #FBFAF8;
        border-right: 1px solid var(--border);
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1200px;
    }

    .hero-title {
        font-size: 2.7rem;
        font-weight: 800;
        letter-spacing: -0.03em;
        color: var(--text);
        margin-bottom: 0.3rem;
    }

    .hero-subtitle {
        font-size: 1.05rem;
        color: var(--muted);
        margin-bottom: 1.8rem;
    }

    .soft-card {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 22px;
        padding: 1.3rem;
        box-shadow: 0 8px 28px rgba(31, 31, 28, 0.04);
        margin-bottom: 1rem;
    }

    .mini-card {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 20px;
        padding: 1.1rem 1.2rem;
        box-shadow: 0 4px 18px rgba(31, 31, 28, 0.04);
    }

    .metric-label {
        color: var(--muted);
        font-size: 0.92rem;
        margin-bottom: 0.2rem;
    }

    .metric-value {
        color: var(--text);
        font-size: 1.8rem;
        font-weight: 800;
    }

    .section-title {
        font-size: 1.3rem;
        font-weight: 800;
        color: var(--text);
        margin: 1.2rem 0 0.7rem 0;
    }

    .section-subtitle {
        color: var(--muted);
        margin-top: -0.1rem;
        margin-bottom: 1rem;
    }

    .menu-preview {
        background: #FAFAF8;
        border: 1px solid var(--border);
        border-radius: 18px;
        padding: 1rem;
        margin-top: 0.7rem;
    }

    .meal-title {
        font-size: 0.98rem;
        font-weight: 700;
        color: var(--text);
        margin: 0.7rem 0 0.2rem 0;
    }

    .small-muted {
        color: var(--muted);
        font-size: 0.93rem;
        line-height: 1.55;
    }

    .big-question {
        text-align: center;
        padding: 1.6rem 1rem 0.6rem 1rem;
    }

    .big-question h2 {
        font-size: 2rem;
        margin-bottom: 0.4rem;
        letter-spacing: -0.02em;
    }

    .big-question p {
        color: var(--muted);
        font-size: 1rem;
        max-width: 700px;
        margin: 0 auto;
    }

    .plan-day {
        background: #FCFCFA;
        border: 1px solid var(--border);
        border-radius: 18px;
        padding: 0.95rem;
        min-height: 118px;
    }

    .plan-day-title {
        font-size: 0.88rem;
        color: var(--muted);
        margin-bottom: 0.2rem;
    }

    .plan-day-menu {
        font-size: 1rem;
        font-weight: 800;
        color: var(--text);
        margin-bottom: 0.35rem;
    }

    .checklist-category {
        font-size: 1.1rem;
        font-weight: 800;
        margin: 1rem 0 0.6rem 0;
    }

    .pill {
        display: inline-block;
        border: 1px solid var(--border);
        background: var(--soft);
        color: var(--text);
        padding: 0.35rem 0.7rem;
        border-radius: 999px;
        font-size: 0.88rem;
        margin-right: 0.4rem;
        margin-bottom: 0.4rem;
    }

    .stButton > button,
    .stDownloadButton > button {
        border-radius: 14px !important;
        border: 1px solid var(--border) !important;
        background: var(--card) !important;
        color: var(--text) !important;
        font-weight: 600 !important;
        box-shadow: none !important;
    }

    .stButton > button:hover,
    .stDownloadButton > button:hover {
        border-color: var(--accent-dark) !important;
        background: #F7F5F0 !important;
    }

    div[data-baseweb="select"] > div,
    .stTextInput input,
    .stTextArea textarea,
    .stNumberInput input {
        border-radius: 14px !important;
        border: 1px solid var(--border) !important;
        background: #FFFFFF !important;
    }

    .stRadio > div {
        gap: 0.65rem;
    }

    .stCheckbox {
        background: #FCFCFA;
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 0.55rem 0.8rem;
        margin-bottom: 0.45rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if not os.path.exists(PDF_FOLDER):
    os.makedirs(PDF_FOLDER)

# ==================== NGROK ====================
if "ngrok_url" not in st.session_state:
    try:
        if NGROK_AUTHTOKEN and NGROK_DOMAIN:
            ngrok.set_auth_token(NGROK_AUTHTOKEN)
            tunnel = ngrok.connect(addr=8501, domain=NGROK_DOMAIN)
            st.session_state.ngrok_url = tunnel.public_url
        else:
            st.session_state.ngrok_url = None
    except Exception:
        st.session_state.ngrok_url = None

# ==================== ACCESO PUBLICO ====================
def is_from_public_domain():
    try:
        host = st.context.headers.get("host", "").lower()
        if "ngrok" in host or "ngrok-free.dev" in host or "ngrok-free.app" in host:
            return True

        if st.session_state.get("ngrok_url"):
            public_host = st.session_state.ngrok_url.split("//")[1].split("/")[0].lower()
            return public_host in host
    except Exception:
        pass
    return False

if is_from_public_domain():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not st.session_state.authenticated:
        st.markdown('<div class="hero-title">🔒 Acceso privado</div>', unsafe_allow_html=True)
        st.markdown('<div class="hero-subtitle">Esta app es solo para uso autorizado.</div>', unsafe_allow_html=True)
        with st.container():
            st.markdown('<div class="soft-card">', unsafe_allow_html=True)
            password_input = st.text_input("Ingresa la contraseña", type="password")
            if st.button("Entrar", use_container_width=True):
                if password_input == PUBLIC_ACCESS_PASSWORD:
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("Contraseña incorrecta")
            st.markdown('</div>', unsafe_allow_html=True)
        st.stop()

# ==================== DB ====================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS menu_sets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_plan TEXT,
            pdf_path TEXT,
            menus_json TEXT,
            fecha TEXT
        )
        """
    )

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS usage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            tipo TEXT,
            detalle TEXT,
            accedido_desde TEXT
        )
        """
    )

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS generated_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            menu_set_id INTEGER,
            favorite_menu INTEGER,
            plan_json TEXT,
            created_at TEXT
        )
        """
    )

    conn.commit()
    conn.close()

init_db()


def registrar_evento(tipo: str, detalle: str):
    if not is_from_public_domain():
        return

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO usage_logs (timestamp, tipo, detalle, accedido_desde)
        VALUES (?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            tipo,
            detalle,
            "dominio_publico_ngrok",
        ),
    )
    conn.commit()
    conn.close()


def guardar_plan(nombre_plan, pdf_path, menus_json):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO menu_sets (nombre_plan, pdf_path, menus_json, fecha)
        VALUES (?, ?, ?, ?)
        """,
        (
            nombre_plan,
            pdf_path,
            menus_json,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()


def cargar_planes():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM menu_sets ORDER BY id DESC", conn)
    conn.close()
    return df


def eliminar_plan(plan_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("SELECT pdf_path FROM menu_sets WHERE id = ?", (plan_id,))
    result = c.fetchone()

    if result and result[0]:
        pdf_path = result[0]
        if os.path.exists(pdf_path):
            try:
                os.remove(pdf_path)
            except Exception:
                pass

    c.execute("DELETE FROM menu_sets WHERE id = ?", (plan_id,))
    c.execute("DELETE FROM generated_plans WHERE menu_set_id = ?", (plan_id,))
    conn.commit()
    conn.close()


def cargar_logs():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM usage_logs ORDER BY timestamp DESC", conn)
    conn.close()
    return df


def guardar_plan_15_dias(menu_set_id, favorite_menu, plan_data):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM generated_plans WHERE menu_set_id = ?", (menu_set_id,))
    c.execute(
        """
        INSERT INTO generated_plans (menu_set_id, favorite_menu, plan_json, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (
            menu_set_id,
            favorite_menu,
            json.dumps(plan_data, ensure_ascii=False),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()


def cargar_plan_15_dias(menu_set_id):
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query(
        "SELECT * FROM generated_plans WHERE menu_set_id = ? ORDER BY id DESC LIMIT 1",
        conn,
        params=(menu_set_id,),
    )
    conn.close()
    return df

# ==================== HELPERS DE TEXTO ====================
def strip_accents(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    return text.encode("ascii", "ignore").decode("ascii")


def normalize_for_search(text: str) -> str:
    if not text:
        return ""
    text = strip_accents(text).lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_token(text: str) -> str:
    if not text:
        return ""
    text = strip_accents(text).lower().strip()
    text = re.sub(r"[^\w\s/]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def limpiar_linea(line: str) -> str:
    if not line:
        return ""
    line = line.replace("\r", " ").replace("\n", " ")
    line = re.sub(r"\s+", " ", line).strip()
    return line


def should_skip_line(line: str) -> bool:
    raw = line.strip()
    low = normalize_token(raw)

    if not low:
        return True

    basura = [
        "ln oscar marquez",
        "eat to fit",
        "nutrifit oscar",
        "nutrifitoscar",
        "instagram",
        "lista de super",
        "lista de equivalencias",
        "control de porciones",
        "para el antojo",
        "menu",
        "---",
    ]

    if "@" in raw:
        return True

    return any(b in low for b in basura)

# ==================== PDF ====================
def guardar_pdf(uploaded_file):
    if uploaded_file is None:
        return None

    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uploaded_file.name}"
    filepath = os.path.join(PDF_FOLDER, filename)

    with open(filepath, "wb") as f:
        f.write(uploaded_file.getbuffer())

    return filepath


def extract_text_with_fitz(pdf_path):
    doc = fitz.open(pdf_path)
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text("text") or ""
        pages.append({"page_number": i + 1, "text": text})
    doc.close()
    return pages


def page_looks_like_menu(text: str) -> bool:
    clean = normalize_for_search(text)
    compact = re.sub(r"\s+", "", clean)

    excluded = [
        "listadesuper",
        "listadeequivalencias",
        "controldeporciones",
        "paraelantojo",
        "alimentoeq",
    ]
    if any(x in compact for x in excluded):
        return False

    has_menu = "menu" in compact
    has_desayuno = "desayuno" in compact
    has_colacion = "colacion" in compact
    has_comida = "comida" in compact
    has_cena = "cena" in compact

    section_count = sum([has_desayuno, has_colacion, has_comida, has_cena])
    return has_menu and section_count >= 2


def extract_menu_pages(pdf_path):
    pages = extract_text_with_fitz(pdf_path)
    return [page for page in pages if page_looks_like_menu(page["text"])]


def cleanup_section_text(text: str) -> str:
    if not text:
        return ""

    lines = [limpiar_linea(x) for x in text.split("\n")]
    cleaned = []

    for line in lines:
        if not line:
            continue
        if should_skip_line(line):
            continue
        cleaned.append(line)

    seen = set()
    unique = []
    for item in cleaned:
        marker = item.lower()
        if marker not in seen:
            unique.append(item)
            seen.add(marker)

    return "\n".join(unique).strip()


def parse_menu_page(page_text: str):
    raw = page_text.replace("\r", "\n")
    raw = re.sub(r"\n{2,}", "\n", raw)

    filtered_lines = []
    for line in raw.split("\n"):
        line = limpiar_linea(line)
        if not line:
            continue
        if should_skip_line(line):
            continue
        filtered_lines.append(line)

    filtered_text = "\n".join(filtered_lines)
    pattern = re.compile(r"(Desayuno|Colaci[oó]n|Comida|Cena)\.?\s*", re.IGNORECASE)
    matches = list(pattern.finditer(filtered_text))

    sections = {
        "desayuno": "",
        "colacion_1": "",
        "comida": "",
        "colacion_2": "",
        "cena": "",
    }

    colacion_count = 0

    for idx, match in enumerate(matches):
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(filtered_text)

        header = normalize_token(match.group(1))
        content = filtered_text[start:end].strip()
        content = cleanup_section_text(content)

        if header == "desayuno":
            sections["desayuno"] = content
        elif header == "comida":
            sections["comida"] = content
        elif header == "cena":
            sections["cena"] = content
        elif header == "colacion":
            colacion_count += 1
            if colacion_count == 1:
                sections["colacion_1"] = content
            elif colacion_count == 2:
                sections["colacion_2"] = content

    return sections


def extract_menus_from_pdf(pdf_path):
    menu_pages = extract_menu_pages(pdf_path)
    menus = []

    for idx, page in enumerate(menu_pages, start=1):
        sections = parse_menu_page(page["text"])
        sections["menu_numero"] = idx
        sections["page_number"] = page["page_number"]
        menus.append(sections)

    return menus


def render_menu(menu):
    st.markdown('<div class="menu-preview">', unsafe_allow_html=True)

    def meal_block(title, content):
        if content:
            st.markdown(f'<div class="meal-title">{title}</div>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="small-muted">{content.replace(chr(10), "<br>")}</div>',
                unsafe_allow_html=True,
            )

    meal_block("Desayuno", menu.get("desayuno"))
    meal_block("Colación 1", menu.get("colacion_1"))
    meal_block("Comida", menu.get("comida"))
    meal_block("Colación 2", menu.get("colacion_2"))
    meal_block("Cena", menu.get("cena"))

    if not any(menu.get(k) for k in ["desayuno", "colacion_1", "comida", "colacion_2", "cena"]):
        st.warning("Este menú quedó vacío al parsearse.")

    st.markdown('</div>', unsafe_allow_html=True)

# ==================== INGREDIENTES ====================
def parse_number(value: str):
    if not value:
        return None
    value = value.strip().replace("½", "1/2").replace("¼", "1/4").replace("¾", "3/4")
    try:
        if "/" in value:
            return float(Fraction(value))
        return float(value)
    except Exception:
        return None


def normalize_ingredient_name(name: str) -> str:
    name = normalize_token(name)

    aliases = {
        "pechuga de pollo": "pollo",
        "pollo asada": "pollo",
        "pollo": "pollo",
        "tinga de pollo": "pollo",
        "bistec de res": "bistec",
        "bistec": "bistec",
        "pescado": "pescado",
        "filete de pescado": "pescado",
        "salmon": "salmon",
        "leche light": "leche",
        "leche": "leche",
        "fresas": "fresas",
        "blueberries": "blueberries",
        "pina": "piña",
        "melon": "melón",
        "platano": "plátano",
        "manzana": "manzana",
        "naranja": "naranja",
        "toronja": "toronja",
        "aguacate": "aguacate",
        "espinaca cocida": "espinaca",
        "espinaca": "espinaca",
        "champinones": "champiñones",
        "pimientos": "pimientos",
        "zanahoria": "zanahoria",
        "calabaza": "calabaza",
        "verduras": "verduras",
        "pico": "pico de gallo",
        "pico de gallo": "pico de gallo",
        "arroz": "arroz",
        "queso panela": "queso panela",
        "queso oaxaca": "queso oaxaca",
        "jamon de pavo": "jamón de pavo",
        "aceite oleico": "aceite oleico",
        "proteina sin carbohidratos": "proteína",
        "proteina": "proteína",
        "nopales": "nopales",
        "lechuga": "lechuga",
        "cebolla": "cebolla",
        "cebollita cambray": "cebolla",
        "galletas salmas": "galletas salmas",
        "salmas": "galletas salmas",
        "yogurt bebible chobani": "yogurt bebible chobani",
        "yogurt flip chobani": "yogurt flip chobani",
        "yogurt chobani split": "yogurt chobani split",
        "yogurt chobani": "yogurt chobani",
        "yogurt bajo en grasa estilo griego de yoplait": "yogurt griego yoplait",
        "yogurt": "yogurt",
        "pan integral": "pan integral",
        "tortilla de maiz": "tortilla de maíz",
        "tortillas de maiz": "tortilla de maíz",
        "tortilla de harina integral": "tortilla de harina integral",
        "tortillas de harina integral": "tortilla de harina integral",
        "tortilla de nopal": "tortilla de nopal",
        "tortillas de nopal": "tortilla de nopal",
        "tostadas susalia": "tostadas susalia",
        "totopos susalia": "totopos susalia",
        "platano con canela": "plátano",
        "salsa verde o roja": "salsa",
        "guacamole": "guacamole",
        "mayonesa light": "mayonesa light",
        "queso cottage": "queso cottage",
    }

    for key, value in aliases.items():
        if key in name:
            return value
    return name


def normalize_unit(unit: str) -> str:
    unit = unit.lower().strip()
    mapping = {
        "tazas": "taza",
        "paquetes": "paquete",
        "piezas": "pieza",
        "pz": "pieza",
        "pzas": "pieza",
        "rebanadas": "rebanada",
        "cucharaditas": "cucharadita",
        "cucharadas": "cucharada",
        "tortillas": "pieza",
        "tortilla": "pieza",
        "manzanas": "pieza",
        "manzana": "pieza",
        "naranjas": "pieza",
        "naranja": "pieza",
        "yogurt": "pieza",
        "uvas": "pieza",
        "tostadas": "pieza",
        "tostada": "pieza",
        "salmas": "pieza",
    }
    return mapping.get(unit, unit)


def extract_ingredients_from_text(text: str):
    if not text:
        return []

    working = text.lower().replace("½", "1/2").replace("¼", "1/4").replace("¾", "3/4")
    working = working.replace("\n", " | ")
    items = []

    pattern_1 = re.compile(
        r"(\d+(?:/\d+)?)\s*"
        r"(g|ml|taza|tazas|cucharadita|cucharaditas|cucharada|cucharadas|scoop|paquete|paquetes|rebanada|rebanadas)\s*"
        r"de\s+([a-záéíóúñ\s]+?)(?= con | y | en | \||,|$)",
        re.IGNORECASE,
    )

    pattern_2 = re.compile(
        r"(\d+(?:/\d+)?)\s*"
        r"(tortilla|tortillas|manzana|manzanas|naranja|naranjas|toronja|yogurt|uvas|tostadas|salmas|tostada|paquete|paquetes)\b"
        r"(?:\s+de\s+([a-záéíóúñ\s]+?))?(?= con | y | en | \||,|$)",
        re.IGNORECASE,
    )

    pattern_3 = re.compile(r"(\d+(?:/\d+)?)\s*(yogurt(?:\s+[a-záéíóúñ]+){0,6})", re.IGNORECASE)

    for match in pattern_1.finditer(working):
        qty = parse_number(match.group(1))
        unit = normalize_unit(match.group(2).strip().lower())
        ingredient = normalize_ingredient_name(match.group(3).strip())
        if qty is not None and ingredient:
            items.append((ingredient, unit, qty))

    for match in pattern_2.finditer(working):
        qty = parse_number(match.group(1))
        unit = match.group(2).strip().lower()
        extra = (match.group(3) or "").strip()

        ingredient = ""
        final_unit = "pieza"

        if unit in ["manzana", "manzanas"]:
            ingredient = "manzana"
        elif unit in ["naranja", "naranjas"]:
            ingredient = "naranja"
        elif unit == "toronja":
            ingredient = "toronja"
        elif unit == "yogurt":
            ingredient = extra if extra else "yogurt"
        elif unit in ["tortilla", "tortillas"]:
            ingredient = f"tortilla de {extra}" if extra else "tortilla"
        elif unit == "uvas":
            ingredient = "uvas"
        elif unit in ["tostadas", "tostada"]:
            ingredient = "tostadas" if not extra else f"tostadas {extra}"
        elif unit == "salmas":
            ingredient = "galletas salmas"
        elif unit in ["paquete", "paquetes"]:
            ingredient = extra if extra else "paquete"
            final_unit = "paquete"
        else:
            ingredient = unit

        ingredient = normalize_ingredient_name(ingredient)
        if qty is not None and ingredient:
            items.append((ingredient, final_unit, qty))

    for match in pattern_3.finditer(working):
        qty = parse_number(match.group(1))
        ingredient = normalize_ingredient_name(match.group(2).strip())
        if qty is not None and ingredient:
            items.append((ingredient, "pieza", qty))

    dedup = []
    seen = set()
    for item in items:
        if item not in seen:
            dedup.append(item)
            seen.add(item)

    return dedup


def build_shopping_list_from_plan(day_plan, menus_by_number):
    shopping = defaultdict(lambda: defaultdict(float))

    for day in day_plan:
        menu_number = day["menu_numero"]
        menu = menus_by_number.get(menu_number)
        if not menu:
            continue

        for section in ["desayuno", "colacion_1", "comida", "colacion_2", "cena"]:
            text = menu.get(section, "")
            ingredients = extract_ingredients_from_text(text)
            for ingredient, unit, qty in ingredients:
                unit = normalize_unit(unit)
                if ingredient == "proteína" and unit == "g":
                    continue
                shopping[ingredient][unit] += qty

    rows = []
    for ingredient, units in shopping.items():
        for unit, total in units.items():
            rows.append({
                "Ingrediente": ingredient,
                "Unidad": unit,
                "Cantidad total": round(total, 2),
            })

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(by=["Ingrediente", "Unidad"]).reset_index(drop=True)
    return df


def categorize_ingredient(name: str) -> str:
    n = normalize_token(name)

    if any(x in n for x in ["pollo", "bistec", "pescado", "salmon", "jamon", "proteina", "yogurt", "leche"]):
        return "Proteínas y lácteos"
    if any(x in n for x in ["queso"]):
        return "Quesos"
    if any(x in n for x in ["fresas", "blueberries", "pina", "melon", "platano", "manzana", "naranja", "toronja", "uvas"]):
        return "Frutas"
    if any(x in n for x in ["lechuga", "espinaca", "zanahoria", "calabaza", "pimientos", "nopales", "cebolla", "verduras", "pico de gallo", "aguacate", "salsa"]):
        return "Verduras y extras"
    if any(x in n for x in ["tortilla", "pan integral", "galletas salmas", "arroz", "tostadas", "totopos", "bolillo"]):
        return "Cereales y panes"
    if any(x in n for x in ["aceite", "mayonesa", "guacamole", "queso cottage"]):
        return "Condimentos y complementos"
    return "Otros"

# ==================== PLANIFICADOR ====================
def generate_weighted_15_day_plan(menus, favorite_menu_number, seed=None):
    menu_numbers = [menu["menu_numero"] for menu in menus]
    if favorite_menu_number not in menu_numbers:
        favorite_menu_number = menu_numbers[0]

    counts = {num: 3 for num in menu_numbers}
    counts[favorite_menu_number] += 3

    total = sum(counts.values())
    while total < 15:
        for num in menu_numbers:
            if total < 15:
                counts[num] += 1
                total += 1

    while total > 15:
        for num in menu_numbers:
            if num != favorite_menu_number and counts[num] > 1 and total > 15:
                counts[num] -= 1
                total -= 1

    sequence = []
    for num, qty in counts.items():
        sequence.extend([num] * qty)

    rng = random.Random(seed)
    rng.shuffle(sequence)

    plan = []
    for i, menu_number in enumerate(sequence, start=1):
        plan.append({"dia": i, "menu_numero": menu_number})

    return plan

# ==================== SIDEBAR ====================
with st.sidebar:
    st.markdown("### 🥗 Meal Prep Planner")
    st.caption("Versión aesthetic y funcional")

    opcion = st.radio(
        "Navegación",
        ["Inicio", "Subir plan", "Planificador 15 días", "Lista del súper", "Historial", "Dashboard"],
        label_visibility="visible",
    )

    st.markdown("---")
    if st.session_state.get("ngrok_url"):
        st.caption("Acceso público")
        st.code(st.session_state.ngrok_url)

    st.session_state.show_dev = st.checkbox("Mostrar modo desarrolladora", value=st.session_state.get("show_dev", False))

# ==================== HEADER GLOBAL ====================
st.markdown('<div class="hero-title">Meal Prep Planner</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="hero-subtitle">Organiza la dieta de Fátima, personaliza sus 15 días y transforma la lista del súper en algo mucho más práctico.</div>',
    unsafe_allow_html=True,
)

# ==================== PAGINAS ====================
if opcion == "Inicio":
    planes = cargar_planes()
    total_planes = len(planes)
    total_menus = 0
    ultimo_plan = "Aún no hay planes"

    if not planes.empty:
        ultimo_plan = planes.iloc[0]["nombre_plan"]
        for _, row in planes.iterrows():
            menus = json.loads(row["menus_json"]) if row["menus_json"] else []
            total_menus += len(menus)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown('<div class="mini-card"><div class="metric-label">Planes guardados</div><div class="metric-value">%s</div></div>' % total_planes, unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="mini-card"><div class="metric-label">Menús detectados</div><div class="metric-value">%s</div></div>' % total_menus, unsafe_allow_html=True)
    with c3:
        st.markdown('<div class="mini-card"><div class="metric-label">Último plan</div><div class="metric-value" style="font-size:1.1rem;">%s</div></div>' % ultimo_plan, unsafe_allow_html=True)

    st.markdown("<div class='section-title'>Acciones rápidas</div>", unsafe_allow_html=True)
    a1, a2, a3, a4 = st.columns(4)
    with a1:
        st.markdown('<div class="soft-card"><strong>➕ Subir nuevo plan</strong><div class="small-muted">Carga el PDF y detecta los menús automáticamente.</div></div>', unsafe_allow_html=True)
    with a2:
        st.markdown('<div class="soft-card"><strong>📅 Planificador 15 días</strong><div class="small-muted">Pregunta a Fátima cuál es su menú favorito y personaliza la planeación.</div></div>', unsafe_allow_html=True)
    with a3:
        st.markdown('<div class="soft-card"><strong>🛒 Lista del súper</strong><div class="small-muted">Convierte la planeación en un checklist práctico por categorías.</div></div>', unsafe_allow_html=True)
    with a4:
        st.markdown('<div class="soft-card"><strong>📚 Historial</strong><div class="small-muted">Consulta, descarga o elimina planes guardados.</div></div>', unsafe_allow_html=True)

    st.markdown('<div class="soft-card"><div class="section-title" style="margin-top:0;">Cómo funciona</div><div class="small-muted">1. Subes el PDF.<br>2. La app detecta los menús.<br>3. Fátima elige su menú favorito.<br>4. Se genera un plan de 15 días.<br>5. Se arma una lista del súper en formato checklist.</div></div>', unsafe_allow_html=True)

elif opcion == "Subir plan":
    st.markdown('<div class="soft-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title" style="margin-top:0;">Subir PDF de la dieta</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-subtitle">Carga el archivo y revisa cómo quedó el parseo antes de guardarlo.</div>', unsafe_allow_html=True)

    nombre_plan = st.text_input("Nombre del plan", placeholder="Ej. Plan Fátima abril")
    uploaded_pdf = st.file_uploader("Sube el PDF", type=["pdf"])

    if uploaded_pdf is not None:
        progress = st.progress(0, text="Preparando archivo...")
        status_box = st.empty()

        progress.progress(18, text="Guardando PDF...")
        pdf_path = guardar_pdf(uploaded_pdf)

        progress.progress(52, text="Leyendo el contenido del PDF...")
        status_box.info("Analizando páginas y detectando menús...")
        menus_extraidos = extract_menus_from_pdf(pdf_path)

        progress.progress(82, text="Organizando comidas...")
        total_menus = len(menus_extraidos)

        progress.progress(100, text="Todo listo")
        status_box.success(f"Se detectaron {total_menus} menús.")

        if not menus_extraidos:
            st.error("No se detectaron menús en el PDF.")
        else:
            st.success("Ya puedes revisar los menús antes de guardar el plan.")
            for menu in menus_extraidos:
                with st.expander(f"Menú {menu['menu_numero']} · página {menu['page_number']}"):
                    render_menu(menu)

            if st.button("💾 Guardar plan", use_container_width=True, disabled=not nombre_plan.strip()):
                guardar_plan(
                    nombre_plan=nombre_plan.strip(),
                    pdf_path=pdf_path,
                    menus_json=json.dumps(menus_extraidos, ensure_ascii=False),
                )
                registrar_evento("plan_guardado", nombre_plan.strip())
                st.success("Plan guardado correctamente.")
                st.rerun()

            if not nombre_plan.strip():
                st.warning("Escribe un nombre para habilitar el botón de guardar.")

    st.markdown('</div>', unsafe_allow_html=True)

elif opcion == "Planificador 15 días":
    st.markdown('<div class="soft-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title" style="margin-top:0;">Planificador de 15 días</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-subtitle">Aquí es donde Fátima personaliza su planeación. Su menú favorito aparecerá más veces.</div>', unsafe_allow_html=True)

    df = cargar_planes()
    if df.empty:
        st.info("Primero guarda al menos un plan para poder generar la planeación.")
    else:
        selected_id = st.selectbox(
            "Selecciona un plan",
            df["id"].tolist(),
            format_func=lambda x: df[df["id"] == x]["nombre_plan"].values[0],
        )

        row = df[df["id"] == selected_id].iloc[0]
        menus = json.loads(row["menus_json"]) if row["menus_json"] else []

        st.markdown(
            """
            <div class="big-question">
                <h2>¿Cuál es tu menú favorito?</h2>
                <p>Selecciona el menú que más te gusta para crear una propuesta de 15 días más adaptada a tus gustos. Ese menú aparecerá con mayor frecuencia.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        cols = st.columns(2)
        selected_favorite = st.session_state.get("selected_favorite")

        for idx, menu in enumerate(menus):
            col = cols[idx % 2]
            with col:
                st.markdown('<div class="soft-card">', unsafe_allow_html=True)
                st.markdown(f"### Menú {menu['menu_numero']}")
                preview_parts = []
                if menu.get("desayuno"):
                    preview_parts.append(f"<span class='pill'>Desayuno</span>")
                if menu.get("colacion_1"):
                    preview_parts.append(f"<span class='pill'>Colación 1</span>")
                if menu.get("comida"):
                    preview_parts.append(f"<span class='pill'>Comida</span>")
                if menu.get("colacion_2"):
                    preview_parts.append(f"<span class='pill'>Colación 2</span>")
                if menu.get("cena"):
                    preview_parts.append(f"<span class='pill'>Cena</span>")
                st.markdown("".join(preview_parts), unsafe_allow_html=True)
                render_menu(menu)
                if st.button(f"Elegir menú {menu['menu_numero']}", key=f"fav_{menu['menu_numero']}", use_container_width=True):
                    st.session_state.selected_favorite = menu["menu_numero"]
                    selected_favorite = menu["menu_numero"]
                    st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)

        if selected_favorite:
            st.success(f"Elegiste como favorito el menú {selected_favorite}.")
            if st.button("✨ Generar mi plan de 15 días", use_container_width=True):
                day_plan = generate_weighted_15_day_plan(menus, selected_favorite)
                guardar_plan_15_dias(selected_id, selected_favorite, day_plan)
                registrar_evento("plan_15_dias_generado", f"Plan {selected_id} · favorito {selected_favorite}")
                st.success("Plan de 15 días generado correctamente.")
                st.rerun()

        generated_df = cargar_plan_15_dias(selected_id)
        if not generated_df.empty:
            favorite_menu = int(generated_df.iloc[0]["favorite_menu"])
            plan_data = json.loads(generated_df.iloc[0]["plan_json"])

            st.markdown("<div class='section-title'>Tu planeación de 15 días</div>", unsafe_allow_html=True)
            st.caption(f"Menú favorito seleccionado: Menú {favorite_menu}")

            plan_cols = st.columns(3)
            for i, day in enumerate(plan_data):
                with plan_cols[i % 3]:
                    st.markdown(
                        f"""
                        <div class="plan-day">
                            <div class="plan-day-title">Día {day['dia']}</div>
                            <div class="plan-day-menu">Menú {day['menu_numero']}</div>
                            <div class="small-muted">Planeación sugerida para facilitar compras y organización.</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    st.markdown('</div>', unsafe_allow_html=True)

elif opcion == "Lista del súper":
    st.markdown('<div class="soft-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title" style="margin-top:0;">Lista del súper</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-subtitle">Convierte tu planeación de 15 días en un checklist práctico por categorías.</div>', unsafe_allow_html=True)

    df = cargar_planes()
    if df.empty:
        st.info("Todavía no hay planes guardados.")
    else:
        selected_id = st.selectbox(
            "Selecciona un plan",
            df["id"].tolist(),
            format_func=lambda x: df[df["id"] == x]["nombre_plan"].values[0],
            key="shopping_plan_selector",
        )

        row = df[df["id"] == selected_id].iloc[0]
        menus = json.loads(row["menus_json"]) if row["menus_json"] else []
        generated_df = cargar_plan_15_dias(selected_id)

        if generated_df.empty:
            st.warning("Primero genera el plan de 15 días para crear la lista del súper.")
        else:
            plan_data = json.loads(generated_df.iloc[0]["plan_json"])
            menus_by_number = {m["menu_numero"]: m for m in menus}
            shopping_df = build_shopping_list_from_plan(plan_data, menus_by_number)

            if shopping_df.empty:
                st.warning("No se pudieron detectar ingredientes automáticamente todavía.")
            else:
                shopping_df["Categoría"] = shopping_df["Ingrediente"].apply(categorize_ingredient)
                shopping_df["Display"] = shopping_df.apply(
                    lambda r: f"{r['Ingrediente']} — {r['Cantidad total']} {r['Unidad']}", axis=1
                )

                if "shopping_checks" not in st.session_state:
                    st.session_state.shopping_checks = {}

                done = 0
                total = len(shopping_df)
                for _, row_item in shopping_df.iterrows():
                    key = f"check_{selected_id}_{row_item['Ingrediente']}_{row_item['Unidad']}"
                    if st.session_state.shopping_checks.get(key):
                        done += 1

                st.progress(done / total if total else 0)
                st.caption(f"{done} / {total} ingredientes comprados")

                categorias_orden = [
                    "Proteínas y lácteos",
                    "Quesos",
                    "Frutas",
                    "Verduras y extras",
                    "Cereales y panes",
                    "Condimentos y complementos",
                    "Otros",
                ]

                for categoria in categorias_orden:
                    subset = shopping_df[shopping_df["Categoría"] == categoria].copy()
                    if not subset.empty:
                        st.markdown(f'<div class="checklist-category">🧺 {categoria}</div>', unsafe_allow_html=True)
                        for _, row_item in subset.iterrows():
                            key = f"check_{selected_id}_{row_item['Ingrediente']}_{row_item['Unidad']}"
                            current_value = st.session_state.shopping_checks.get(key, False)
                            new_value = st.checkbox(row_item["Display"], value=current_value, key=f"ui_{key}")
                            st.session_state.shopping_checks[key] = new_value

    st.markdown('</div>', unsafe_allow_html=True)

elif opcion == "Historial":
    st.markdown('<div class="section-title">Historial de planes</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-subtitle">Consulta tus planes guardados, revisa sus menús y administra tus archivos.</div>', unsafe_allow_html=True)

    df = cargar_planes()
    if df.empty:
        st.info("Todavía no hay planes guardados.")
    else:
        for _, row in df.iterrows():
            menus = json.loads(row["menus_json"]) if row["menus_json"] else []
            st.markdown('<div class="soft-card">', unsafe_allow_html=True)
            st.markdown(f"### {row['nombre_plan']}")
            st.caption(f"Guardado el {row['fecha']}")
            st.write(f"**Total de menús:** {len(menus)}")

            tabs = st.tabs([f"Menú {i+1}" for i in range(len(menus))]) if menus else []
            for i, menu in enumerate(menus):
                with tabs[i]:
                    render_menu(menu)

            col1, col2 = st.columns(2)
            with col1:
                if row["pdf_path"]:
                    try:
                        with open(row["pdf_path"], "rb") as f:
                            st.download_button(
                                label="📄 Descargar PDF",
                                data=f,
                                file_name=os.path.basename(row["pdf_path"]),
                                mime="application/pdf",
                                key=f"pdf_{row['id']}",
                                use_container_width=True,
                            )
                    except Exception:
                        st.warning("No se pudo abrir el PDF guardado.")

            with col2:
                if st.button("🗑️ Eliminar plan", key=f"del_{row['id']}", use_container_width=True):
                    eliminar_plan(row["id"])
                    registrar_evento("plan_eliminado", row["nombre_plan"])
                    st.success("Plan eliminado.")
                    st.rerun()

            st.markdown('</div>', unsafe_allow_html=True)

elif opcion == "Dashboard":
    st.markdown('<div class="section-title">Dashboard</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-subtitle">Visualizaciones del uso de ingredientes, menús y planes guardados.</div>', unsafe_allow_html=True)

    df = cargar_planes()
    if df.empty:
        st.info("Todavía no hay datos suficientes para mostrar visualizaciones.")
    else:
        total_planes = len(df)
        total_menus = 0
        ingredient_counter = defaultdict(int)
        category_counter = defaultdict(int)
        plan_count_counter = defaultdict(int)

        for _, row in df.iterrows():
            menus = json.loads(row["menus_json"]) if row["menus_json"] else []
            total_menus += len(menus)
            for menu in menus:
                plan_count_counter[f"Menú {menu['menu_numero']}"] += 1
                for section in ["desayuno", "colacion_1", "comida", "colacion_2", "cena"]:
                    text = menu.get(section, "")
                    ingredients = extract_ingredients_from_text(text)
                    for ingredient, unit, qty in ingredients:
                        ingredient_counter[ingredient] += 1
                        category_counter[categorize_ingredient(ingredient)] += 1

        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="mini-card"><div class="metric-label">Planes guardados</div><div class="metric-value">%s</div></div>' % total_planes, unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="mini-card"><div class="metric-label">Menús totales</div><div class="metric-value">%s</div></div>' % total_menus, unsafe_allow_html=True)

        st.markdown("### 📈 Planes guardados por fecha")
        df_chart = df.copy()
        df_chart["fecha_dt"] = pd.to_datetime(df_chart["fecha"])
        planes_por_fecha = df_chart.groupby(df_chart["fecha_dt"].dt.date).size().reset_index(name="Planes")
        planes_por_fecha.columns = ["Fecha", "Planes"]
        if not planes_por_fecha.empty:
            st.line_chart(planes_por_fecha.set_index("Fecha"))

        if ingredient_counter:
            top_ingredientes = pd.DataFrame(
                sorted(ingredient_counter.items(), key=lambda x: x[1], reverse=True)[:10],
                columns=["Ingrediente", "Frecuencia"],
            )
            st.markdown("### 🥑 Top 10 ingredientes más usados")
            st.bar_chart(top_ingredientes.set_index("Ingrediente"))

        if category_counter:
            top_categorias = pd.DataFrame(
                sorted(category_counter.items(), key=lambda x: x[1], reverse=True),
                columns=["Categoría", "Frecuencia"],
            )
            st.markdown("### 🧺 Categorías más usadas")
            st.bar_chart(top_categorias.set_index("Categoría"))

        generated_rows = []
        for plan_id in df["id"].tolist():
            generated_df = cargar_plan_15_dias(plan_id)
            if not generated_df.empty:
                plan_data = json.loads(generated_df.iloc[0]["plan_json"])
                for item in plan_data:
                    generated_rows.append(item)

        if generated_rows:
            df_generated = pd.DataFrame(generated_rows)
            freq = df_generated["menu_numero"].value_counts().sort_index().rename_axis("Menú").reset_index(name="Frecuencia")
            freq["Menú"] = freq["Menú"].astype(str).apply(lambda x: f"Menú {x}")
            st.markdown("### 🍽️ Frecuencia de menús en las planeaciones de 15 días")
            st.bar_chart(freq.set_index("Menú"))

if st.session_state.get("show_dev"):
    st.markdown("---")
    st.markdown('<div class="section-title">Modo desarrolladora</div>', unsafe_allow_html=True)
    password = st.text_input("Contraseña de desarrolladora", type="password")
    if password == DEVELOPER_PASSWORD:
        logs = cargar_logs()
        if logs.empty:
            st.info("Aún no hay eventos registrados desde el dominio público.")
        else:
            st.dataframe(logs, use_container_width=True)
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Total eventos", len(logs))
            with col2:
                st.metric("Último evento", logs.iloc[0]["timestamp"])
            logs["date"] = pd.to_datetime(logs["timestamp"]).dt.date
            eventos_por_dia = logs.groupby("date").size()
            st.bar_chart(eventos_por_dia, use_container_width=True)
    elif password:
        st.warning("Contraseña incorrecta.")

st.caption("💾 Datos guardados en SQLite: mealprep.db")
