# app_tunnel_cuenta.py
# TipSplit – Calculadora de Propinas y División de Cuenta
# + NGROK tunneling (estable con cache_resource)
# + Persistencia SOLO si entra por URL pública (tipsplit_historial.json)
#
# IMPORTANTE: st.set_page_config() DEBE ser el primer comando de Streamlit.
#
# Ejecuta:
#   streamlit run app_tunnel_cuenta.py
# (Opcional si tu red bloquea websockets/cors)
#   streamlit run app_tunnel_cuenta.py --server.enableCORS false --server.enableXsrfProtection false

import os
import json
import math
from datetime import datetime

import streamlit as st

# ✅ PRIMER COMANDO STREAMLIT
st.set_page_config(
    page_title="TipSplit – Calculadora de Propinas y División de Cuenta",
    page_icon="💸",
    layout="centered",
    initial_sidebar_state="collapsed",
)

import ngrok
from dotenv import load_dotenv

# ==================== NGROK TUNNELING (estable) ====================
load_dotenv()

HISTORIAL_FILE = "tipsplit_historial.json"

@st.cache_resource
def start_ngrok():
    """Inicia ngrok UNA sola vez por sesión de servidor."""
    authtoken = os.getenv("NGROK_AUTHTOKEN")
    domain = os.getenv("NGROK_DOMAIN")  # opcional

    if not authtoken:
        return None, "⚠️ No se encontró NGROK_AUTHTOKEN en el .env"

    try:
        if domain:
            listener = ngrok.forward(addr=8501, authtoken=authtoken, domain=domain)
        else:
            listener = ngrok.forward(addr=8501, authtoken=authtoken)
        return listener.url(), None
    except Exception as e:
        return None, f"❌ Error al iniciar ngrok: {e}"

if "ngrok_url" not in st.session_state:
    url, err = start_ngrok()
    if err:
        print(err)
    else:
        st.session_state.ngrok_url = url
        print("✅ ¡Túnel ngrok iniciado correctamente!")
        print(f"🌍 URL pública: {url}")
        print(f"🔗 Solo las acciones desde este enlace guardarán en {HISTORIAL_FILE}")

def is_from_public_domain() -> bool:
    """True SOLO si el usuario entró por el host ngrok."""
    try:
        host = st.context.headers.get("host", "").lower()
        if "ngrok" in host or "ngrok-free.app" in host or "ngrok-free.dev" in host:
            return True
        if "ngrok_url" in st.session_state:
            public_host = st.session_state.ngrok_url.split("//")[1].split("/")[0].lower()
            return public_host in host
    except Exception:
        pass
    return False

def cargar_historial_archivo():
    if os.path.exists(HISTORIAL_FILE):
        try:
            with open(HISTORIAL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def guardar_historial_archivo(hist):
    with open(HISTORIAL_FILE, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=4)

def registrar_evento_tipsplit(evento: dict):
    """SOLO guarda si viene del dominio público (ngrok)."""
    if not is_from_public_domain():
        return

    historial = cargar_historial_archivo()
    payload = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "accedido_desde": "dominio_publico_ngrok",
        **evento,
    }
    historial.append(payload)
    guardar_historial_archivo(historial)

# ==================== ESTILO (financiero minimalista) ====================
st.markdown(
    """
    <style>
      :root{
        --mint:#2FBF9F;
        --mint_soft:#E9FBF6;
        --bg:#F6F8FA;
        --card:#FFFFFF;
        --muted:#6B7280;
        --border:#E6EAF0;
      }
      .stApp{ background: linear-gradient(180deg, #FFFFFF 0%, var(--bg) 100%); }
      .wrap{ max-width: 900px; margin: 0 auto; }
      .hero-title{ font-size: 2.1rem; font-weight: 780; letter-spacing: -0.6px; margin-bottom: 0.2rem; }
      .hero-subtitle{ color: var(--muted); font-size: 1.0rem; margin-top: 0; margin-bottom: 1rem; }
      .card{
        background: var(--card); border: 1px solid var(--border); border-radius: 18px;
        padding: 18px 18px 14px 18px; box-shadow: 0 8px 20px rgba(17, 24, 39, 0.04);
      }
      .card-soft{
        background: linear-gradient(180deg, var(--mint_soft) 0%, #FFFFFF 85%);
        border: 1px solid rgba(47,191,159,0.22); border-radius: 18px;
        padding: 18px 18px 14px 18px; box-shadow: 0 8px 20px rgba(17, 24, 39, 0.04);
      }
      .divider{ height: 1px; background: var(--border); margin: 14px 0; }
      .tag{
        display:inline-block; padding: 6px 10px; border-radius: 999px; font-size: 0.85rem;
        border: 1px solid rgba(47,191,159,0.25); background: rgba(47,191,159,0.08); color: #0F766E;
      }
      div.stButton > button{
        border-radius: 14px !important; border: 1px solid rgba(47,191,159,0.35) !important;
        background: var(--mint) !important; color: white !important; padding: 0.6rem 1rem !important;
        font-weight: 650 !important;
      }
      div.stButton > button:hover{ filter: brightness(0.97); }
      .stNumberInput input, .stTextInput input{ border-radius: 12px !important; }
      [data-testid="stMetric"]{
        background: var(--card); border: 1px solid var(--border); border-radius: 18px;
        padding: 14px 14px 10px 14px; box-shadow: 0 8px 20px rgba(17, 24, 39, 0.04);
      }
      [data-testid="stMetricLabel"]{ color: var(--muted); font-weight: 650; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==================== HELPERS ====================
def clamp_non_negative(value: float) -> float:
    try:
        v = float(value)
    except Exception:
        return 0.0
    if math.isnan(v) or math.isinf(v):
        return 0.0
    return max(v, 0.0)

def round2(value: float) -> float:
    try:
        v = float(value)
    except Exception:
        return 0.0
    if math.isnan(v) or math.isinf(v):
        return 0.0
    return float(f"{v:.2f}")

def fmt_money(amount: float, symbol: str) -> str:
    a = round2(amount)
    return f"{symbol}{a:,.2f}"

def reset_app():
    keys_to_clear = [
        "moneda", "tasa_a_mxn", "pais", "auto_propina",
        "total_cuenta", "propina_pct", "num_personas", "equitable",
        "montos_individuales", "nombres_personas", "last_calc",
        "historial_grupo"
    ]
    for k in keys_to_clear:
        if k in st.session_state:
            del st.session_state[k]
    st.rerun()

# ==================== CONVERSIÓN OFFLINE (predeterminados) ====================
DEFAULT_RATES_TO_MXN = {
    "USD": 17.00,
    "EUR": 18.50,
    "GBP": 21.50,
    "CAD": 12.60,
    "MXN": 1.00,
}
def get_default_rate(cur: str) -> float:
    return float(DEFAULT_RATES_TO_MXN.get(cur, 1.0))

# ==================== STATE INICIAL ====================
if "moneda" not in st.session_state:
    st.session_state.moneda = "MXN"
if "tasa_a_mxn" not in st.session_state:
    st.session_state.tasa_a_mxn = 1.0
if "pais" not in st.session_state:
    st.session_state.pais = "México"
if "auto_propina" not in st.session_state:
    st.session_state.auto_propina = True

if "total_cuenta" not in st.session_state:
    st.session_state.total_cuenta = 0.0
if "propina_pct" not in st.session_state:
    st.session_state.propina_pct = 0.15
if "num_personas" not in st.session_state:
    st.session_state.num_personas = 2
if "equitable" not in st.session_state:
    st.session_state.equitable = True

if "montos_individuales" not in st.session_state:
    st.session_state.montos_individuales = []
if "nombres_personas" not in st.session_state:
    st.session_state.nombres_personas = []

if "last_calc" not in st.session_state:
    st.session_state.last_calc = None

if "historial_grupo" not in st.session_state:
    st.session_state.historial_grupo = []

# ==================== PROPINA POR PAÍS (heurística) ====================
pais_a_propina_sugerida = {
    "México": 0.12,
    "Estados Unidos": 0.18,
    "Canadá": 0.15,
    "España": 0.10,
    "Francia": 0.10,
    "Reino Unido": 0.12,
    "Alemania": 0.10,
    "Italia": 0.10,
    "Brasil": 0.10,
    "Argentina": 0.10,
    "Colombia": 0.10,
    "Chile": 0.10,
    "Japón": 0.10,
    "Australia": 0.10,
    "Otro / Prefiero elegir yo": None,
}

propina_opciones = {"10%": 0.10, "12%": 0.12, "15%": 0.15, "18%": 0.18, "20%": 0.20}
def nearest_tip_label(target: float) -> str:
    best = min(propina_opciones.items(), key=lambda kv: abs(kv[1] - target))
    return best[0]

# ==================== SIDEBAR: URL pública + Historial archivo ====================
with st.sidebar:
    st.header("🌍 Acceso público (ngrok)")
    if "ngrok_url" in st.session_state:
        st.success(f"URL pública:\n{st.session_state.ngrok_url}")
        st.caption(f"✅ Solo desde este enlace se escribe {HISTORIAL_FILE}.")
    else:
        st.warning("No hay URL pública. Revisa tu .env y la terminal.")

    st.divider()
    st.header("🗂️ Historial (archivo)")
    if is_from_public_domain():
        st.success("Estás usando el dominio público ✅")
    else:
        st.info("Estás en localhost (NO se escribe archivo).")

    if st.button("Ver últimos 10 eventos (archivo)"):
        hist = cargar_historial_archivo()
        if not hist:
            st.info("Aún no hay eventos en el archivo.")
        else:
            st.json(hist[-10:])

    st.caption(f"Archivo: {HISTORIAL_FILE}")

# ==================== UI PRINCIPAL ====================
st.markdown('<div class="wrap">', unsafe_allow_html=True)

st.markdown(
    """
    <div class="card-soft">
      <div class="tag">💸 TipSplit</div>
      <div class="hero-title">TipSplit – Calculadora de Propinas y División de Cuenta</div>
      <div class="hero-subtitle">
        Moneda + conversión a MXN (offline), propina sugerida por país y balance/historial del grupo 👥🍽️
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.image(
    "https://images.unsplash.com/photo-1414235077428-338989a2e8c0?auto=format&fit=crop&w=1400&q=80",
    caption="🍽️ Un cierre perfecto para una buena comida.",
    use_container_width=True,
)

col_r1, col_r2 = st.columns([1, 1])
with col_r1:
    st.button("Reiniciar cálculo", on_click=reset_app)
with col_r2:
    st.session_state.auto_propina = st.toggle(
        "Auto propina por país",
        value=st.session_state.auto_propina,
        help="Ajusta la propina sugerida según el país (puedes editarla con el slider).",
    )

st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

# ==================== MONEDA Y PAÍS ====================
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("💱 Moneda y país")

monedas = {
    "MXN (Peso mexicano)": ("MXN", "$"),
    "USD (Dólar estadounidense)": ("USD", "US$"),
    "EUR (Euro)": ("EUR", "€"),
    "GBP (Libra esterlina)": ("GBP", "£"),
    "CAD (Dólar canadiense)": ("CAD", "C$"),
}
moneda_label = st.selectbox("Moneda de la cuenta", options=list(monedas.keys()))
codigo_moneda, simbolo = monedas[moneda_label]
st.session_state.moneda = codigo_moneda

pais = st.selectbox("País (para sugerencia de propina)", options=list(pais_a_propina_sugerida.keys()))
st.session_state.pais = pais

if codigo_moneda == "MXN":
    st.session_state.tasa_a_mxn = 1.0
    st.caption("Conversión a MXN: tu cuenta ya está en pesos mexicanos ✅")
else:
    if "moneda_prev" not in st.session_state:
        st.session_state.moneda_prev = codigo_moneda
    if st.session_state.moneda_prev != codigo_moneda:
        st.session_state.tasa_a_mxn = get_default_rate(codigo_moneda)
        st.session_state.moneda_prev = codigo_moneda
    if clamp_non_negative(st.session_state.tasa_a_mxn) <= 0:
        st.session_state.tasa_a_mxn = get_default_rate(codigo_moneda)

    st.caption(
        f"💡 Predeterminado offline: 1 {codigo_moneda} ≈ {get_default_rate(codigo_moneda):.4f} MXN (estimado). "
        "Puedes cambiarlo manualmente."
    )

    st.session_state.tasa_a_mxn = st.number_input(
        f"Tasa de conversión (1 {codigo_moneda} = ? MXN)",
        min_value=0.0,
        value=float(st.session_state.tasa_a_mxn),
        step=0.1,
        format="%.4f",
        help="Editable. Si tienes tasa exacta, cámbiala aquí.",
    )

    if st.button("Usar predeterminado offline"):
        st.session_state.tasa_a_mxn = get_default_rate(codigo_moneda)
        st.success(f"Listo ✅ 1 {codigo_moneda} ≈ {st.session_state.tasa_a_mxn:.4f} MXN (offline)")

    if st.session_state.tasa_a_mxn > 0:
        inv = 1.0 / st.session_state.tasa_a_mxn
        st.caption(f"Referencia: 1 MXN ≈ {inv:.6f} {codigo_moneda}")

    with st.expander("Ver estimados offline MXN vs otras monedas"):
        st.caption("Valores aproximados precargados (no requieren internet).")
        cols = st.columns(4)
        show = [("USD", "US$"), ("EUR", "€"), ("GBP", "£"), ("CAD", "C$")]
        for i, (cur, _sym) in enumerate(show):
            with cols[i]:
                st.metric(f"{cur} → MXN", f"{get_default_rate(cur):.4f}")
        st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
        cols2 = st.columns(4)
        for i, (cur, _sym) in enumerate(show):
            with cols2[i]:
                r = get_default_rate(cur)
                st.metric(f"MXN → {cur}", f"{(1.0/r):.6f}")

st.markdown("</div>", unsafe_allow_html=True)

# ==================== DATOS DE LA CUENTA ====================
st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("🧾 Datos de la cuenta")

st.session_state.total_cuenta = st.number_input(
    f"Total de la cuenta ({codigo_moneda})",
    min_value=0.0,
    value=float(st.session_state.total_cuenta),
    step=10.0,
    format="%.2f",
)

st.session_state.num_personas = int(
    st.number_input("Número de personas", min_value=0, value=int(st.session_state.num_personas), step=1)
)

sugerida = pais_a_propina_sugerida.get(st.session_state.pais, None)
if st.session_state.auto_propina and sugerida is not None:
    tip_label_default = nearest_tip_label(sugerida)
else:
    tip_label_default = nearest_tip_label(st.session_state.propina_pct)

propina_label = st.select_slider("Porcentaje de propina", options=list(propina_opciones.keys()), value=tip_label_default)
st.session_state.propina_pct = propina_opciones[propina_label]

if st.session_state.auto_propina and sugerida is not None:
    st.caption(f"📌 Sugerencia por país ({st.session_state.pais}): ~{int(sugerida*100)}% (seleccionada la más cercana: {propina_label}).")

st.session_state.equitable = st.checkbox(
    "Dividir equitativamente",
    value=bool(st.session_state.equitable),
    help="Si no es equitativo, podrás ingresar cuánto consumió cada persona.",
)

n = int(st.session_state.num_personas)
if n < 0:
    n = 0

montos = []
nombres = []

if not st.session_state.equitable:
    st.markdown("**✍️ Consumo por persona (sin propina):**")

    if len(st.session_state.montos_individuales) != n:
        st.session_state.montos_individuales = [0.0 for _ in range(n)]
    if len(st.session_state.nombres_personas) != n:
        st.session_state.nombres_personas = [f"Persona {i+1}" for i in range(n)]

    col1, col2 = st.columns([1.2, 1.0])
    for i in range(n):
        with col1:
            st.session_state.nombres_personas[i] = st.text_input(
                f"Nombre {i+1}",
                value=st.session_state.nombres_personas[i],
                key=f"nombre_{i}",
            )
        with col2:
            st.session_state.montos_individuales[i] = st.number_input(
                f"Consumo {i+1} ({codigo_moneda})",
                min_value=0.0,
                value=float(st.session_state.montos_individuales[i]),
                step=10.0,
                format="%.2f",
                key=f"consumo_{i}",
            )

    nombres = [str(x).strip() if str(x).strip() else f"Persona {i+1}" for i, x in enumerate(st.session_state.nombres_personas)]
    montos = [clamp_non_negative(x) for x in st.session_state.montos_individuales]

st.markdown("</div>", unsafe_allow_html=True)

# ==================== VALIDACIONES ====================
st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

total_cuenta = clamp_non_negative(st.session_state.total_cuenta)
tip_pct = float(st.session_state.propina_pct)
num_personas = int(st.session_state.num_personas)
tasa_a_mxn = clamp_non_negative(st.session_state.tasa_a_mxn)

error = None
warn = None

if num_personas == 0:
    error = "❌ El número de personas no puede ser 0."
elif codigo_moneda != "MXN" and tasa_a_mxn <= 0:
    error = "❌ La tasa de conversión a MXN debe ser mayor que 0."
elif total_cuenta < 0:
    error = "❌ El total de la cuenta no puede ser negativo."
elif (not st.session_state.equitable) and len(montos) != num_personas:
    error = "❌ El número de montos individuales no coincide con el número de personas."

if not error and (not st.session_state.equitable) and sum(montos) > 0:
    if abs(sum(montos) - total_cuenta) / max(total_cuenta, 1e-9) > 0.02:
        warn = "⚠️ La suma de consumos no coincide con el total (diferencia > 2%). Se usará la proporción de consumos para repartir la propina."

if error:
    st.error(error)
if warn:
    st.info(warn)

# ==================== CÁLCULOS ====================
if not error:
    propina = total_cuenta * tip_pct
    total_con_propina = total_cuenta + propina

    if st.session_state.equitable:
        por_persona = total_con_propina / num_personas
        pagos_individuales = [por_persona for _ in range(num_personas)]
        nombres_calc = [f"Persona {i+1}" for i in range(num_personas)]
        modo = "equitativo"
    else:
        suma_consumos = sum(montos)
        base_ref = suma_consumos if suma_consumos > 0 else total_cuenta
        pagos_individuales = []
        for m in montos:
            propor = (m / base_ref) if base_ref > 0 else 0.0
            pagos_individuales.append(m + propina * propor)
        nombres_calc = nombres
        modo = "proporcional"

    st.session_state.last_calc = {
        "modo": modo,
        "propina": round2(propina),
        "total_con_propina": round2(total_con_propina),
        "por_persona": round2(sum(pagos_individuales) / max(num_personas, 1)),
        "pagos_individuales": [round2(x) for x in pagos_individuales],
        "nombres": list(nombres_calc),
        "total_cuenta": round2(total_cuenta),
        "tip_pct": tip_pct,
        "moneda": codigo_moneda,
        "simbolo": simbolo,
        "tasa_a_mxn": tasa_a_mxn,
        "pais": st.session_state.pais,
    }

# ==================== RESULTADOS ====================
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("✅ Resultados")

if st.session_state.last_calc is None:
    st.info("Ingresa los datos para ver los resultados 💸")
else:
    calc = st.session_state.last_calc
    sym = calc["simbolo"]

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Monto de propina 💸", fmt_money(calc["propina"], sym))
    with c2:
        st.metric("Total con propina 🍽️", fmt_money(calc["total_con_propina"], sym))
    with c3:
        st.metric("Promedio por persona 👥", fmt_money(calc["por_persona"], sym))

    if calc["moneda"] != "MXN":
        to_mxn = lambda x: x * calc["tasa_a_mxn"]
        st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
        st.markdown("**Conversión a MXN (con tu tasa):**")
        d1, d2, d3 = st.columns(3)
        with d1:
            st.metric("Propina en MXN 💸", fmt_money(to_mxn(calc["propina"]), "$"))
        with d2:
            st.metric("Total en MXN 🍽️", fmt_money(to_mxn(calc["total_con_propina"]), "$"))
        with d3:
            st.metric("Promedio en MXN 👥", fmt_money(to_mxn(calc["por_persona"]), "$"))

    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.markdown("**Detalle por persona:**")
    for i, name in enumerate(calc["nombres"], start=1):
        st.write(f"- {name}: **{fmt_money(calc['pagos_individuales'][i-1], sym)}**")

    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.success("La amistad sigue intacta 🤝" if calc["propina"] > 0 else "Cada quien paga lo justo 😎")

    col_s1, col_s2 = st.columns([1, 2])
    with col_s1:
        if st.button("Guardar en historial 💾"):
            fingerprint = (
                calc["total_cuenta"], calc["tip_pct"], calc["moneda"], calc["tasa_a_mxn"], calc["pais"],
                tuple(calc["pagos_individuales"]), tuple(calc["nombres"]), calc["modo"],
            )
            if st.session_state.historial_grupo and st.session_state.historial_grupo[-1].get("fingerprint") == fingerprint:
                st.info("Este cálculo ya está guardado como el último ✅")
            else:
                st.session_state.historial_grupo.append(
                    {
                        "fingerprint": fingerprint,
                        "total_cuenta": calc["total_cuenta"],
                        "propina": calc["propina"],
                        "total_con_propina": calc["total_con_propina"],
                        "moneda": calc["moneda"],
                        "simbolo": calc["simbolo"],
                        "tasa_a_mxn": calc["tasa_a_mxn"],
                        "pais": calc["pais"],
                        "tip_pct": calc["tip_pct"],
                        "modo": calc["modo"],
                        "nombres": list(calc["nombres"]),
                        "pagos_individuales": list(calc["pagos_individuales"]),
                    }
                )

                registrar_evento_tipsplit({
                    "tipo": "guardar_en_historial",
                    "moneda": calc["moneda"],
                    "pais": calc["pais"],
                    "total_cuenta": calc["total_cuenta"],
                    "propina": calc["propina"],
                    "total_con_propina": calc["total_con_propina"],
                    "tip_pct": calc["tip_pct"],
                    "modo": calc["modo"],
                    "n_personas": len(calc["nombres"]),
                })

                st.success(
                    f"Guardado ✅ (también se escribió en {HISTORIAL_FILE})"
                    if is_from_public_domain()
                    else "Guardado ✅ (solo en memoria; en localhost no se escribe archivo)"
                )

    with col_s2:
        st.caption("💡 Historial del grupo vive hasta reiniciar. El archivo JSON solo se escribe desde ngrok.")

st.markdown("</div>", unsafe_allow_html=True)

# ==================== HISTORIAL Y BALANCE (memoria) ====================
st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("📚 Historial y balance del grupo")

if not st.session_state.historial_grupo:
    st.info("Aún no hay cuentas guardadas. Calcula una cuenta y presiona **Guardar en historial 💾**.")
else:
    vista = st.radio(
        "Ver balance en:",
        options=["Todo convertido a MXN", "Moneda original (solo informativo)"],
        horizontal=True,
    )

    total_base_acum = 0.0
    total_propina_acum = 0.0
    total_final_acum = 0.0
    balance_persona = {}

    for idx, item in enumerate(st.session_state.historial_grupo, start=1):
        sym = item["simbolo"]
        moneda = item["moneda"]
        tasa = item["tasa_a_mxn"]

        if vista == "Todo convertido a MXN":
            to_mxn = lambda x: x * tasa if moneda != "MXN" else x
            base = to_mxn(item["total_cuenta"])
            tip = to_mxn(item["propina"])
            tot = to_mxn(item["total_con_propina"])
            pagos = [to_mxn(x) for x in item["pagos_individuales"]]
            sym_show = "$"
        else:
            base = item["total_cuenta"]
            tip = item["propina"]
            tot = item["total_con_propina"]
            pagos = item["pagos_individuales"]
            sym_show = sym

        total_base_acum += base
        total_propina_acum += tip
        total_final_acum += tot

        for name, pay in zip(item["nombres"], pagos):
            balance_persona[name] = balance_persona.get(name, 0.0) + pay

        with st.expander(f"Cuenta #{idx} • {item['pais']} • Propina {int(item['tip_pct']*100)}% • {item['modo']}"):
            st.write(f"- Cuenta base: **{fmt_money(base, sym_show)}**")
            st.write(f"- Propina: **{fmt_money(tip, sym_show)}**")
            st.write(f"- Total con propina: **{fmt_money(tot, sym_show)}**")
            st.write("**Detalle por persona:**")
            for name, pay in zip(item["nombres"], pagos):
                st.write(f"- {name}: **{fmt_money(pay, sym_show)}**")

    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    sym_tot = "$" if vista == "Todo convertido a MXN" else ""
    with c1:
        st.metric("Cuenta base acumulada 🍽️", f"{sym_tot}{round2(total_base_acum):,.2f}")
    with c2:
        st.metric("Propina acumulada 💸", f"{sym_tot}{round2(total_propina_acum):,.2f}")
    with c3:
        st.metric("Total acumulado 👥", f"{sym_tot}{round2(total_final_acum):,.2f}")

    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.markdown("**Balance por persona (acumulado):**")
    ordenado = sorted(balance_persona.items(), key=lambda kv: kv[1], reverse=True)
    for i, (name, amt) in enumerate(ordenado, start=1):
        if vista == "Todo convertido a MXN":
            st.write(f"{i}. {name}: **{fmt_money(amt, '$')}**")
        else:
            st.write(f"{i}. {name}: **{round2(amt):,.2f}** (suma en monedas mixtas)")

    if vista != "Todo convertido a MXN":
        st.caption("🧠 Nota: 'Moneda original' mezcla monedas (solo informativo). Para balance real usa 'Todo convertido a MXN'.")

st.markdown("</div>", unsafe_allow_html=True)

# ==================== PIE ====================
st.markdown(
    """
    <div style="text-align:center; color:#6B7280; margin-top: 18px; font-size: 0.9rem;">
      Hecho para dividir sin drama 💸🍽️👥
    </div>
    """,
    unsafe_allow_html=True,
)