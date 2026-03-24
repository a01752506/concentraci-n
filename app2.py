# app.py
# TipSplit – Calculadora de Propinas y División de Cuenta
# Ejecuta con: streamlit run app.py

import streamlit as st
import matplotlib.pyplot as plt

# -----------------------------
# Configuración general
# -----------------------------
st.set_page_config(
    page_title="TipSplit – Calculadora de Propinas y División de Cuenta",
    page_icon="💸",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# -----------------------------
# Estilos (minimalista financiero)
# -----------------------------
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

      .stApp{
        background: linear-gradient(180deg, #FFFFFF 0%, var(--bg) 100%);
      }

      /* Contenedor centrado */
      .wrap{
        max-width: 820px;
        margin: 0 auto;
      }

      /* Título y subtítulo */
      .hero-title{
        font-size: 2.1rem;
        font-weight: 750;
        letter-spacing: -0.5px;
        margin-bottom: 0.2rem;
      }
      .hero-subtitle{
        color: var(--muted);
        font-size: 1.0rem;
        margin-top: 0;
        margin-bottom: 1rem;
      }

      /* Tarjetas */
      .card{
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 18px;
        padding: 18px 18px 14px 18px;
        box-shadow: 0 8px 20px rgba(17, 24, 39, 0.04);
      }
      .card-soft{
        background: linear-gradient(180deg, var(--mint_soft) 0%, #FFFFFF 85%);
        border: 1px solid rgba(47,191,159,0.22);
        border-radius: 18px;
        padding: 18px 18px 14px 18px;
        box-shadow: 0 8px 20px rgba(17, 24, 39, 0.04);
      }

      /* Separadores finos */
      .divider{
        height: 1px;
        background: var(--border);
        margin: 14px 0;
      }

      /* Etiquetas */
      .tag{
        display:inline-block;
        padding: 6px 10px;
        border-radius: 999px;
        font-size: 0.85rem;
        border: 1px solid rgba(47,191,159,0.25);
        background: rgba(47,191,159,0.08);
        color: #0F766E;
      }

      /* Botones */
      div.stButton > button{
        border-radius: 14px !important;
        border: 1px solid rgba(47,191,159,0.35) !important;
        background: var(--mint) !important;
        color: white !important;
        padding: 0.6rem 1rem !important;
        font-weight: 650 !important;
      }
      div.stButton > button:hover{
        filter: brightness(0.97);
      }

      /* Inputs (sutil) */
      .stNumberInput input{
        border-radius: 12px !important;
      }

      /* st.metric: alineación y “look” */
      [data-testid="stMetric"]{
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 18px;
        padding: 14px 14px 10px 14px;
        box-shadow: 0 8px 20px rgba(17, 24, 39, 0.04);
      }
      [data-testid="stMetricLabel"]{
        color: var(--muted);
        font-weight: 650;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------
# Helpers (validación y cálculo)
# -----------------------------
def clamp_non_negative(value: float) -> float:
    try:
        v = float(value)
    except Exception:
        return 0.0
    return max(v, 0.0)

def round2(value: float) -> float:
    return float(f"{value:.2f}")

def reset_app():
    keys_to_clear = [
        "total_cuenta",
        "propina_pct",
        "num_personas",
        "equitable",
        "montos_individuales",
        "mostrar_resumen_visual",
        "last_calc",
    ]
    for k in keys_to_clear:
        if k in st.session_state:
            del st.session_state[k]
    st.rerun()

def calc_equitable(total: float, tip_pct: float, people: int):
    propina = total * tip_pct
    total_con_propina = total + propina
    por_persona = total_con_propina / people
    return propina, total_con_propina, por_persona

def calc_proportional(total: float, tip_pct: float, montos: list[float]):
    suma = sum(montos)
    # Si la suma no coincide con el total, usamos proporciones contra suma de montos (para evitar inconsistencias)
    base_ref = suma if suma > 0 else total

    propina_total = total * tip_pct
    total_con_propina = total + propina_total

    pagos = []
    for m in montos:
        propor = (m / base_ref) if base_ref > 0 else 0.0
        tip_ind = propina_total * propor
        pagos.append(m + tip_ind)

    return propina_total, total_con_propina, pagos

# -----------------------------
# Estado inicial (session_state)
# -----------------------------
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
if "mostrar_resumen_visual" not in st.session_state:
    st.session_state.mostrar_resumen_visual = True
if "last_calc" not in st.session_state:
    st.session_state.last_calc = None

# -----------------------------
# Layout
# -----------------------------
st.markdown('<div class="wrap">', unsafe_allow_html=True)

# Hero (Inicio)
st.markdown(
    """
    <div class="card-soft">
      <div class="tag">💸 TipSplit</div>
      <div class="hero-title">TipSplit – Calculadora de Propinas y División de Cuenta</div>
      <div class="hero-subtitle">
        Divide la cuenta con estilo: calcula propina, total y cuánto paga cada persona 👥🍽️
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Imagen placeholder (restaurante)
st.image(
    "https://images.unsplash.com/photo-1414235077428-338989a2e8c0?auto=format&fit=crop&w=1400&q=80",
    caption="🍽️ Un cierre perfecto para una buena comida.",
    use_container_width=True,
)

# Métricas iniciales (informativas)
col_a, col_b = st.columns(2)
with col_a:
    st.metric("📊 Propina sugerida promedio", "15%")
with col_b:
    st.metric("⚡ División rápida", "Activada" if st.session_state.equitable else "Desactivada")

st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

# Botón reiniciar
col_r1, col_r2 = st.columns([1, 1])
with col_r1:
    st.button("Reiniciar cálculo", on_click=reset_app)
with col_r2:
    st.session_state.mostrar_resumen_visual = st.toggle(
        "Mostrar resumen visual",
        value=st.session_state.mostrar_resumen_visual,
        help="Gráfica simple de pastel: cuenta base vs. propina 📊",
    )

st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

# -----------------------------
# Sección: Datos de la cuenta
# -----------------------------
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("🧾 Datos de la cuenta")

# Inputs principales
st.session_state.total_cuenta = st.number_input(
    "Total de la cuenta",
    min_value=0.0,
    value=float(st.session_state.total_cuenta),
    step=10.0,
    format="%.2f",
    help="Ingresa el total antes de la propina. No se permiten valores negativos.",
)

propina_opciones = {
    "10%": 0.10,
    "12%": 0.12,
    "15%": 0.15,
    "18%": 0.18,
    "20%": 0.20,
}
# Slider con opciones exactas
propina_label = st.select_slider(
    "Porcentaje de propina",
    options=list(propina_opciones.keys()),
    value="15%" if abs(st.session_state.propina_pct - 0.15) < 1e-9 else None,
    help="Selecciona una propina sugerida.",
)
st.session_state.propina_pct = propina_opciones[propina_label]

st.session_state.num_personas = int(
    st.number_input(
        "Número de personas",
        min_value=0,
        value=int(st.session_state.num_personas),
        step=1,
        help="Si es 0, se mostrará un error.",
    )
)

st.session_state.equitable = st.checkbox(
    "Dividir equitativamente",
    value=bool(st.session_state.equitable),
    help="Si no es equitativo, podrás ingresar cuánto consumió cada persona.",
)

montos = []
if not st.session_state.equitable:
    st.markdown("**✍️ Consumo por persona (sin propina):**")
    # Inicializamos lista si no coincide con num_personas
    if len(st.session_state.montos_individuales) != st.session_state.num_personas:
        st.session_state.montos_individuales = [0.0 for _ in range(st.session_state.num_personas)]

    for i in range(st.session_state.num_personas):
        val = st.number_input(
            f"Persona {i+1}",
            min_value=0.0,
            value=float(st.session_state.montos_individuales[i]) if i < len(st.session_state.montos_individuales) else 0.0,
            step=10.0,
            format="%.2f",
        )
        st.session_state.montos_individuales[i] = float(val)

    montos = [clamp_non_negative(x) for x in st.session_state.montos_individuales]

st.markdown("</div>", unsafe_allow_html=True)

st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

# -----------------------------
# Validaciones
# -----------------------------
total_cuenta = clamp_non_negative(st.session_state.total_cuenta)
tip_pct = float(st.session_state.propina_pct)
num_personas = int(st.session_state.num_personas)
equitable = bool(st.session_state.equitable)

error = None
if num_personas == 0:
    error = "❌ El número de personas no puede ser 0."
elif total_cuenta < 0:
    error = "❌ El total de la cuenta no puede ser negativo."
elif not equitable and len(montos) != num_personas:
    error = "❌ El número de montos individuales no coincide con el número de personas."

if error:
    st.error(error)

# -----------------------------
# Cálculos (con persistencia opcional)
# -----------------------------
resultados = None
pagos_individuales = None

if not error:
    if equitable:
        propina, total_con_propina, por_persona = calc_equitable(total_cuenta, tip_pct, num_personas)
        resultados = {
            "propina": round2(propina),
            "total_con_propina": round2(total_con_propina),
            "por_persona": round2(por_persona),
            "modo": "equitativo",
        }
    else:
        propina_total, total_con_propina, pagos = calc_proportional(total_cuenta, tip_pct, montos)
        pagos_individuales = [round2(p) for p in pagos]
        resultados = {
            "propina": round2(propina_total),
            "total_con_propina": round2(total_con_propina),
            "por_persona": round2(sum(pagos_individuales) / num_personas) if num_personas > 0 else 0.0,
            "modo": "proporcional",
        }

    # Guardar último cálculo (persistencia opcional)
    st.session_state.last_calc = {
        "total_cuenta": round2(total_cuenta),
        "tip_pct": tip_pct,
        "num_personas": num_personas,
        "equitable": equitable,
        "montos": [round2(x) for x in montos] if not equitable else None,
        "resultados": resultados,
        "pagos_individuales": pagos_individuales,
    }

# -----------------------------
# Sección: Resultados
# -----------------------------
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("✅ Resultados")

if st.session_state.last_calc is None:
    st.info("Ingresa los datos para ver los resultados 💸")
else:
    res = st.session_state.last_calc["resultados"]

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Monto de propina 💸", f"${res['propina']:.2f}")
    with c2:
        st.metric("Total con propina 🍽️", f"${res['total_con_propina']:.2f}")
    with c3:
        st.metric("Cuánto paga cada persona 👥", f"${res['por_persona']:.2f}")

    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

    # Detalle si es proporcional
    if res["modo"] == "proporcional" and st.session_state.last_calc["pagos_individuales"] is not None:
        st.markdown("**Detalle por persona (incluye propina proporcional):**")
        pagos = st.session_state.last_calc["pagos_individuales"]
        for i, p in enumerate(pagos, start=1):
            st.write(f"- Persona {i}: **${p:.2f}**")

    # Mensaje dinámico (elegante)
    total_tip = res["propina"]
    if total_tip <= 0:
        mensaje = "Cada quien paga lo justo 😎"
    elif total_tip < 0.12 * max(st.session_state.last_calc["total_cuenta"], 0.01):
        mensaje = "La amistad sigue intacta 🤝"
    else:
        mensaje = "Buen servicio, buena vibra 😎🤝"

    st.success(mensaje)

st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Sección opcional: Resumen visual
# -----------------------------
if st.session_state.mostrar_resumen_visual:
    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("📊 Resumen visual")

    if st.session_state.last_calc is None:
        st.info("Aún no hay datos para graficar.")
    else:
        base = float(st.session_state.last_calc["total_cuenta"])
        propina = float(st.session_state.last_calc["resultados"]["propina"])

        # Validación extra por robustez
        base = max(base, 0.0)
        propina = max(propina, 0.0)

        labels = ["Cuenta base", "Propina"]
        values = [base, propina]

        fig, ax = plt.subplots()
        ax.pie(values, labels=labels, autopct=lambda p: f"{p:.0f}%")
        ax.set_title("Distribución del total")

        st.pyplot(fig, clear_figure=True)

    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Footer sutil
# -----------------------------
st.markdown(
    """
    <div style="text-align:center; color:#6B7280; margin-top: 18px; font-size: 0.9rem;">
      Hecho para dividir sin drama 💸🍽️👥
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("</div>", unsafe_allow_html=True)