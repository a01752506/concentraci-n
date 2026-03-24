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

    if menu.get("desayuno"):
        st.write("**Desayuno:**")
        st.text(menu["desayuno"])
        hay_contenido = True

    if menu.get("colacion_1"):
        st.write("**Colación 1:**")
        st.text(menu["colacion_1"])
        hay_contenido = True

    if menu.get("comida"):
        st.write("**Comida:**")
        st.text(menu["comida"])
        hay_contenido = True

    if menu.get("colacion_2"):
        st.write("**Colación 2:**")
        st.text(menu["colacion_2"])
        hay_contenido = True

    if menu.get("cena"):
        st.write("**Cena:**")
        st.text(menu["cena"])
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

# ==================== UI ====================
st.title("🥗 Meal Prep Planner")
st.markdown("### Organiza tu dieta y extrae los menús del PDF")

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

    nombre_plan = st.text_input("Nombre del plan", placeholder="Ej. Plan Fátima abril")
    uploaded_pdf = st.file_uploader("Sube el PDF", type=["pdf"])

    if uploaded_pdf is not None:
        pdf_path = guardar_pdf(uploaded_pdf)
        menus_extraidos = extract_menus_from_pdf(pdf_path)

        st.write(f"Se detectaron **{len(menus_extraidos)}** páginas de menú.")

        if not menus_extraidos:
            st.error("❌ No se detectaron menús en el PDF.")
        else:
            for menu in menus_extraidos:
                with st.expander(f"Menú {menu['menu_numero']} - página {menu['page_number']}"):
                    render_menu(menu)

            if st.button("Guardar plan"):
                if not nombre_plan.strip():
                    st.error("❌ Escribe un nombre para el plan.")
                else:
                    guardar_plan(
                        nombre_plan=nombre_plan.strip(),
                        pdf_path=pdf_path,
                        menus_json=json.dumps(menus_extraidos, ensure_ascii=False)
                    )
                    registrar_evento("plan_guardado", nombre_plan.strip())
                    st.success("✅ Plan guardado correctamente.")
                    st.rerun()

elif opcion == "Historial":
    st.subheader("📚 Historial de planes")

    df = cargar_planes()

    if df.empty:
        st.info("Todavía no hay planes guardados.")
    else:
        st.dataframe(df[["id", "nombre_plan", "fecha"]], use_container_width=True)

        for _, row in df.iterrows():
            with st.expander(f"📋 {row['nombre_plan']} — {row['fecha']}"):
                menus = json.loads(row["menus_json"]) if row["menus_json"] else []

                st.write(f"**Total de menús:** {len(menus)}")

                for menu in menus:
                    st.markdown(f"### Menú {menu['menu_numero']}")
                    render_menu(menu)
                    st.markdown("---")

                if row["pdf_path"]:
                    try:
                        with open(row["pdf_path"], "rb") as f:
                            st.download_button(
                                label="📄 Descargar PDF",
                                data=f,
                                file_name=os.path.basename(row["pdf_path"]),
                                mime="application/pdf",
                                key=f"pdf_{row['id']}"
                            )
                    except Exception:
                        st.warning("No se pudo abrir el PDF guardado.")

                if st.button("🗑️ Eliminar plan", key=f"del_{row['id']}"):
                    eliminar_plan(row["id"])
                    registrar_evento("plan_eliminado", row["nombre_plan"])
                    st.success("Plan eliminado.")
                    st.rerun()

elif opcion == "Lista del súper":
    st.subheader("🛒 Lista del súper")

    df = cargar_planes()

    if df.empty:
        st.info("Todavía no hay planes guardados.")
    else:
        selected_id = st.selectbox(
            "Selecciona un plan",
            df["id"].tolist(),
            format_func=lambda x: df[df["id"] == x]["nombre_plan"].values[0]
        )

        row = df[df["id"] == selected_id].iloc[0]
        menus = json.loads(row["menus_json"]) if row["menus_json"] else []

        st.write(f"**Plan seleccionado:** {row['nombre_plan']}")
        st.write(f"**Total de menús:** {len(menus)}")
        st.write("La lista suma lo necesario para preparar cada uno de los 4 menús una vez.")

        shopping_df = build_shopping_list(menus)

        if shopping_df.empty:
            st.warning("No se pudieron detectar ingredientes automáticamente todavía.")
            with st.expander("Ver menús parseados"):
                for menu in menus:
                    st.markdown(f"### Menú {menu['menu_numero']}")
                    render_menu(menu)
                    st.markdown("---")
        else:
            st.dataframe(shopping_df, use_container_width=True)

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