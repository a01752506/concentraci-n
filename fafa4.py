import streamlit as st
import sqlite3
import pandas as pd
import os
import re
import json
import unicodedata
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
    layout="centered"
)

st.markdown("""
<style>
    .main-title {
        font-size: 2.4rem;
        font-weight: 800;
        margin-bottom: 0.2rem;
    }

    .subtitle {
        font-size: 1.1rem;
        color: #666;
        margin-bottom: 1.5rem;
    }

    .section-card {
        background: #ffffff;
        padding: 1.2rem 1.2rem;
        border-radius: 16px;
        border: 1px solid #e9e9e9;
        box-shadow: 0 2px 10px rgba(0,0,0,0.04);
        margin-bottom: 1rem;
    }

    .menu-box {
        background: #fafafa;
        padding: 1rem;
        border-radius: 14px;
        border: 1px solid #ececec;
        margin-bottom: 0.8rem;
    }

    .meal-title {
        font-size: 1.1rem;
        font-weight: 700;
        color: #2d2d2d;
        margin-top: 0.6rem;
        margin-bottom: 0.3rem;
    }

    .small-muted {
        color: #777;
        font-size: 0.95rem;
    }

    .category-title {
        font-size: 1.2rem;
        font-weight: 800;
        margin-top: 1rem;
        margin-bottom: 0.6rem;
    }
</style>
""", unsafe_allow_html=True)

if not os.path.exists(PDF_FOLDER):
    os.makedirs(PDF_FOLDER)

# ==================== NGROK ====================
if "ngrok_url" not in st.session_state:
    try:
        if NGROK_AUTHTOKEN and NGROK_DOMAIN:
            ngrok.set_auth_token(NGROK_AUTHTOKEN)
            tunnel = ngrok.connect(addr=8501, domain=NGROK_DOMAIN)
            st.session_state.ngrok_url = tunnel.public_url
            print("✅ NGROK INICIADO")
            print(f"🌍 URL PUBLICA: {tunnel.public_url}")
        else:
            print("⚠️ Faltan NGROK_AUTHTOKEN o NGROK_DOMAIN en el .env")
    except Exception as e:
        print(f"❌ Error iniciando ngrok: {e}")

# ==================== ACCESO PUBLICO ====================
def is_from_public_domain():
    try:
        host = st.context.headers.get("host", "").lower()
        if "ngrok" in host or "ngrok-free.dev" in host or "ngrok-free.app" in host:
            return True

        if "ngrok_url" in st.session_state:
            public_host = st.session_state.ngrok_url.split("//")[1].split("/")[0].lower()
            return public_host in host
    except Exception:
        pass
    return False

if is_from_public_domain():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not st.session_state.authenticated:
        st.title("🔒 Acceso privado")
        st.write("Esta app es solo para uso autorizado.")

        password_input = st.text_input("Ingresa la contraseña", type="password")

        if st.button("Entrar"):
            if password_input == PUBLIC_ACCESS_PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Contraseña incorrecta")

        st.stop()

# ==================== DB ====================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS menu_sets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_plan TEXT,
            pdf_path TEXT,
            menus_json TEXT,
            fecha TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS usage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            tipo TEXT,
            detalle TEXT,
            accedido_desde TEXT
        )
    """)

    conn.commit()
    conn.close()

init_db()

def registrar_evento(tipo: str, detalle: str):
    if not is_from_public_domain():
        return

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        INSERT INTO usage_logs (timestamp, tipo, detalle, accedido_desde)
        VALUES (?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        tipo,
        detalle,
        "dominio_publico_ngrok"
    ))
    conn.commit()
    conn.close()

def guardar_plan(nombre_plan, pdf_path, menus_json):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        INSERT INTO menu_sets (nombre_plan, pdf_path, menus_json, fecha)
        VALUES (?, ?, ?, ?)
    """, (
        nombre_plan,
        pdf_path,
        menus_json,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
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
    conn.commit()
    conn.close()

def cargar_logs():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM usage_logs ORDER BY timestamp DESC", conn)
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
        "---"
    ]

    if "@" in raw:
        return True

    for b in basura:
        if b in low:
            return True

    return False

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
        pages.append({
            "page_number": i + 1,
            "text": text
        })

    doc.close()
    return pages

def page_looks_like_menu(text: str) -> bool:
    clean = normalize_for_search(text)
    compact = re.sub(r"\s+", "", clean)

    # excluir páginas que claramente NO son menú
    excluded = [
        "listadesuper",
        "listadeequivalencias",
        "controldeporciones",
        "paraelantojo",
        "alimentoeq"
    ]
    if any(x in compact for x in excluded):
        return False

    # para que sea menú, sí debe aparecer la palabra menu
    has_menu = "menu" in compact

    # y además varias secciones
    has_desayuno = "desayuno" in compact
    has_colacion = "colacion" in compact
    has_comida = "comida" in compact
    has_cena = "cena" in compact

    section_count = sum([has_desayuno, has_colacion, has_comida, has_cena])

    return has_menu and section_count >= 2

def extract_menu_pages(pdf_path):
    pages = extract_text_with_fitz(pdf_path)
    menu_pages = []

    print("\n=========== DEBUG PAGINAS PDF (fitz) ===========")

    for page in pages:
        page_number = page["page_number"]
        text = page["text"]
        clean = normalize_for_search(text)
        compact = re.sub(r"\s+", "", clean)

        print(f"\n--- PAGINA {page_number} ---")
        print("compact[:250] =", compact[:250])

        if page_looks_like_menu(text):
            menu_pages.append(page)
            print(f"✅ PAGINA {page_number} DETECTADA COMO MENU")
        else:
            print(f"❌ PAGINA {page_number} DESCARTADA")

    print(f"\nTOTAL PAGINAS MENU DETECTADAS: {len(menu_pages)}")
    return menu_pages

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

    # quitar duplicados manteniendo orden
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

    # quitar líneas basura primero
    filtered_lines = []
    for line in raw.split("\n"):
        line = limpiar_linea(line)
        if not line:
            continue
        if should_skip_line(line):
            continue
        filtered_lines.append(line)

    filtered_text = "\n".join(filtered_lines)

    # detectar encabezados de sección
    pattern = re.compile(r"(Desayuno|Colaci[oó]n|Comida|Cena)\.?\s*", re.IGNORECASE)
    matches = list(pattern.finditer(filtered_text))

    sections = {
        "desayuno": "",
        "colacion_1": "",
        "comida": "",
        "colacion_2": "",
        "cena": ""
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

        print(f"\n========== MENU {idx} / PAGINA {page['page_number']} ==========")
        print(json.dumps(sections, indent=2, ensure_ascii=False))

    return menus

def render_menu(menu):
    hay_contenido = False

    def meal_block(title, content):
        if content:
            st.markdown(f'<div class="meal-title">{title}</div>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="menu-box"><div class="small-muted">{content.replace(chr(10), "<br>")}</div></div>',
                unsafe_allow_html=True
            )
            return True
        return False

    if meal_block("Desayuno", menu.get("desayuno")):
        hay_contenido = True
    if meal_block("Colación 1", menu.get("colacion_1")):
        hay_contenido = True
    if meal_block("Comida", menu.get("comida")):
        hay_contenido = True
    if meal_block("Colación 2", menu.get("colacion_2")):
        hay_contenido = True
    if meal_block("Cena", menu.get("cena")):
        hay_contenido = True

    if not hay_contenido:
        st.warning("Este menú quedó vacío al parsearse.")

# ==================== INGREDIENTES ====================
def parse_number(value: str):
    if not value:
        return None

    value = value.strip()
    value = value.replace("½", "1/2")
    value = value.replace("¼", "1/4")
    value = value.replace("¾", "3/4")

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
    }

    return mapping.get(unit, unit)


def extract_ingredients_from_text(text: str):
    if not text:
        return []

    working = text.lower()
    working = working.replace("½", "1/2").replace("¼", "1/4").replace("¾", "3/4")
    working = working.replace("\n", " | ")

    items = []

    # 120 g de pollo / 200 ml de leche / 1 taza de fresas
    pattern_1 = re.compile(
        r"(\d+(?:/\d+)?)\s*"
        r"(g|ml|taza|tazas|cucharadita|cucharaditas|cucharada|cucharadas|scoop|paquete|paquetes|rebanada|rebanadas)\s*"
        r"de\s+([a-záéíóúñ\s]+?)(?= con | y | en | \||,|$)",
        re.IGNORECASE
    )

    # 1 tortilla de harina integral / 2 naranjas / 1 yogurt / 18 uvas
    pattern_2 = re.compile(
        r"(\d+(?:/\d+)?)\s*"
        r"(tortilla|tortillas|manzana|manzanas|naranja|naranjas|toronja|yogurt|uvas|tostadas|salmas|tostada|paquete|paquetes)\b"
        r"(?:\s+de\s+([a-záéíóúñ\s]+?))?(?= con | y | en | \||,|$)",
        re.IGNORECASE
    )

    # 1 yogurt bebible chobani / 1 yogurt flip chobani
    pattern_3 = re.compile(
    r"(\d+(?:/\d+)?)\s*(yogurt(?:\s+[a-záéíóúñ]+){0,6})",
    re.IGNORECASE
    )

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
            ingredient = "yogurt"
        elif unit in ["tortilla", "tortillas"]:
            ingredient = f"tortilla de {extra}" if extra else "tortilla"
        elif unit in ["uvas"]:
            ingredient = "uvas"
        elif unit in ["tostadas", "tostada"]:
            ingredient = "tostadas" if not extra else f"tostadas {extra}"
        elif unit in ["salmas"]:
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

    # quitar duplicados exactos
    dedup = []
    seen = set()
    for item in items:
        if item not in seen:
            dedup.append(item)
            seen.add(item)

    return dedup


def build_shopping_list(menus):
    shopping = defaultdict(lambda: defaultdict(float))

    for menu in menus:
        for section in ["desayuno", "colacion_1", "comida", "colacion_2", "cena"]:
            text = menu.get(section, "")
            ingredients = extract_ingredients_from_text(text)

            for ingredient, unit, qty in ingredients:
                unit = normalize_unit(unit)

                # no mezclar proteína en gramos; para esta app mejor dejarla en scoop
                if ingredient == "proteína" and unit == "g":
                    continue

                shopping[ingredient][unit] += qty

    rows = []
    for ingredient, units in shopping.items():
        for unit, total in units.items():
            rows.append({
                "Ingrediente": ingredient,
                "Unidad": unit,
                "Cantidad total": round(total, 2)
            })

    df = pd.DataFrame(rows)

    if not df.empty:
        df = df.sort_values(by=["Ingrediente", "Unidad"]).reset_index(drop=True)

    return df

def categorize_ingredient(name: str) -> str:
    n = normalize_token(name)

    if any(x in n for x in ["pollo", "bistec", "pescado", "salmon", "jamon", "proteina", "yogurt"]):
        return "Proteínas y lácteos"

    if any(x in n for x in ["fresas", "blueberries", "pina", "melon", "platano", "manzana", "naranja", "toronja", "uvas"]):
        return "Frutas"

    if any(x in n for x in ["lechuga", "espinaca", "zanahoria", "calabaza", "pimientos", "nopales", "cebolla", "verduras", "pico de gallo", "aguacate", "salsa"]):
        return "Verduras y extras"

    if any(x in n for x in ["tortilla", "pan integral", "galletas salmas", "arroz", "tostadas", "totopos", "bolillo"]):
        return "Cereales y panes"

    if any(x in n for x in ["aceite", "mayonesa", "guacamole", "queso cottage"]):
        return "Condimentos y complementos"

    if any(x in n for x in ["queso"]):
        return "Quesos"

    return "Otros"

# ==================== UI ====================
st.markdown('<div class="main-title">🥗 Meal Prep Planner</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Organiza la dieta de Fátima, extrae menús y genera una lista del súper inteligente.</div>', unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Menú")
    if "ngrok_url" in st.session_state:
        st.success(f"🌍 App pública:\n{st.session_state.ngrok_url}")

opcion = st.radio(
    "Ir a:",
    ["Inicio", "Subir PDF", "Historial", "Lista del súper", "📊 Logs"]
)

# ==================== PAGINAS ====================
if opcion == "Inicio":
    st.subheader("Bienvenida")

    planes = cargar_planes()

    col1, col2 = st.columns(2)
    with col1:
        st.metric("Planes guardados", len(planes))
    with col2:
        total_pdfs = 0 if planes.empty else planes["pdf_path"].notna().sum()
        st.metric("PDFs subidos", int(total_pdfs))

    st.markdown("---")
    st.write("Con esta app puedes:")
    st.write("- Subir el PDF de la dieta")
    st.write("- Detectar automáticamente las páginas que son menú")
    st.write("- Separar desayuno, colación 1, comida, colación 2 y cena")
    st.write("- Guardar planes en SQLite")
    st.write("- Generar lista del súper sumando los 4 menús")

elif opcion == "Subir PDF":
    st.subheader("📄 Subir PDF de la dieta")

    st.markdown('<div class="section-card">', unsafe_allow_html=True)

    nombre_plan = st.text_input("Nombre del plan", placeholder="Ej. Plan Fátima abril")
    uploaded_pdf = st.file_uploader("Sube el PDF", type=["pdf"])

    if uploaded_pdf is not None:
        progress = st.progress(0, text="Iniciando carga del PDF...")
        status_box = st.empty()

        progress.progress(15, text="Guardando PDF...")
        pdf_path = guardar_pdf(uploaded_pdf)

        progress.progress(45, text="Leyendo contenido del PDF...")
        status_box.info("🔍 Analizando páginas y detectando menús...")

        menus_extraidos = extract_menus_from_pdf(pdf_path)

        progress.progress(80, text="Organizando menús...")
        total_menus = len(menus_extraidos)

        progress.progress(100, text="PDF cargado correctamente")
        status_box.success(f"✅ PDF cargado correctamente. Se detectaron {total_menus} menús.")

        st.write(f"Se detectaron **{total_menus}** páginas de menú.")

        if not menus_extraidos:
            st.error("❌ No se detectaron menús en el PDF.")
        else:
            st.success("✅ Ya puedes revisar los menús antes de guardar el plan.")

            for menu in menus_extraidos:
                with st.expander(f"Menú {menu['menu_numero']} - página {menu['page_number']}"):
                    render_menu(menu)

            guardar_disabled = not nombre_plan.strip()

            if st.button("💾 Guardar plan", disabled=guardar_disabled, use_container_width=True):
                guardar_plan(
                    nombre_plan=nombre_plan.strip(),
                    pdf_path=pdf_path,
                    menus_json=json.dumps(menus_extraidos, ensure_ascii=False)
                )
                registrar_evento("plan_guardado", nombre_plan.strip())
                st.success("✅ Plan guardado correctamente.")
                st.info("El PDF ya fue procesado y el plan quedó guardado en el historial.")
                st.rerun()

            if not nombre_plan.strip():
                st.warning("Escribe un nombre para habilitar el botón de guardar.")

    st.markdown('</div>', unsafe_allow_html=True)

elif opcion == "Historial":
    st.subheader("📚 Historial de planes")

    df = cargar_planes()

    if df.empty:
        st.info("Todavía no hay planes guardados.")
    else:
        # ==================== DASHBOARD ====================
        total_planes = len(df)

        total_menus = 0
        ingredient_counter = defaultdict(int)
        category_counter = defaultdict(int)

        for _, row in df.iterrows():
            menus = json.loads(row["menus_json"]) if row["menus_json"] else []
            total_menus += len(menus)

            for menu in menus:
                for section in ["desayuno", "colacion_1", "comida", "colacion_2", "cena"]:
                    text = menu.get(section, "")
                    ingredients = extract_ingredients_from_text(text)

                    for ingredient, unit, qty in ingredients:
                        ingredient_counter[ingredient] += 1
                        categoria = categorize_ingredient(ingredient)
                        category_counter[categoria] += 1

        col1, col2 = st.columns(2)
        with col1:
            st.metric("📄 Planes guardados", total_planes)
        with col2:
            st.metric("🍽️ Menús totales", total_menus)

        st.markdown("### 📊 Dashboard")

        # Planes por fecha
        df_chart = df.copy()
        df_chart["fecha_dt"] = pd.to_datetime(df_chart["fecha"])
        planes_por_fecha = (
            df_chart.groupby(df_chart["fecha_dt"].dt.date)
            .size()
            .reset_index(name="Planes")
        )
        planes_por_fecha.columns = ["Fecha", "Planes"]

        if not planes_por_fecha.empty:
            st.markdown("**Planes guardados por fecha**")
            st.line_chart(planes_por_fecha.set_index("Fecha"))

        # Ingredientes más usados
        if ingredient_counter:
            top_ingredientes = (
                pd.DataFrame(
                    sorted(ingredient_counter.items(), key=lambda x: x[1], reverse=True)[:10],
                    columns=["Ingrediente", "Frecuencia"]
                )
            )

            st.markdown("**Top 10 ingredientes más usados**")
            st.bar_chart(top_ingredientes.set_index("Ingrediente"))

        # Categorías más usadas
        if category_counter:
            top_categorias = pd.DataFrame(
                sorted(category_counter.items(), key=lambda x: x[1], reverse=True),
                columns=["Categoría", "Frecuencia"]
            )

            st.markdown("**Categorías más usadas**")
            st.bar_chart(top_categorias.set_index("Categoría"))

        st.markdown("---")

        # ==================== HISTORIAL DETALLADO ====================
        st.markdown("### 🗂️ Detalle de planes guardados")
        st.dataframe(df[["id", "nombre_plan", "fecha"]], use_container_width=True)

        for _, row in df.iterrows():
            menus = json.loads(row["menus_json"]) if row["menus_json"] else []

            with st.container():
                st.markdown('<div class="section-card">', unsafe_allow_html=True)
                st.markdown(f"### 📋 {row['nombre_plan']}")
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
                                    use_container_width=True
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

elif opcion == "Lista del súper":
    st.subheader("🛒 Lista del súper")

    df = cargar_planes()

    if df.empty:
        st.info("Todavía no hay planes guardados.")
    else:
        row = None

        selected_id = st.selectbox(
            "Selecciona un plan",
            df["id"].tolist(),
            format_func=lambda x: df[df["id"] == x]["nombre_plan"].values[0]
        )

        row = df[df["id"] == selected_id].iloc[0]
        menus = json.loads(row["menus_json"]) if row["menus_json"] else []

        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.write(f"**Plan seleccionado:** {row['nombre_plan']}")
        st.write(f"**Total de menús:** {len(menus)}")

        multiplicador = st.radio(
        "¿Cuántas veces quieres repetir cada menú?",
        [1, 2, 3, 4],
        horizontal=True
        )

        if multiplicador is None:
            multiplicador = 1

        st.caption(f"La lista está calculada para preparar cada uno de los 4 menús **{multiplicador} vez/veces**.")

        shopping_df = build_shopping_list(menus)

        if shopping_df.empty:
            st.warning("No se pudieron detectar ingredientes automáticamente todavía.")
        else:
            shopping_df["Cantidad total"] = shopping_df["Cantidad total"] * multiplicador
            shopping_df["Categoría"] = shopping_df["Ingrediente"].apply(categorize_ingredient)

            categorias_orden = [
                "Proteínas y lácteos",
                "Quesos",
                "Frutas",
                "Verduras y extras",
                "Cereales y panes",
                "Condimentos y complementos",
                "Otros"
            ]

            for categoria in categorias_orden:
                subset = shopping_df[shopping_df["Categoría"] == categoria].copy()

                if not subset.empty:
                    st.markdown(f'<div class="category-title">🧺 {categoria}</div>', unsafe_allow_html=True)

                    subset = subset[["Ingrediente", "Unidad", "Cantidad total"]]
                    st.dataframe(subset, use_container_width=True, hide_index=True)

        st.markdown('</div>', unsafe_allow_html=True)

elif opcion == "📊 Logs":
    st.subheader("📊 Historial de uso")

    password = st.text_input("Contraseña de desarrollador", type="password")

    if password != DEVELOPER_PASSWORD:
        st.warning("Solo el desarrollador puede ver esta sección.")
        st.stop()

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

st.caption("💾 Datos guardados en SQLite: mealprep.db")