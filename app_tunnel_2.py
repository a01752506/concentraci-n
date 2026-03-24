import streamlit as st
import json
import os
from datetime import datetime
import smtplib
from email.message import EmailMessage
import ngrok
from dotenv import load_dotenv

# ==================== NGROK TUNNELING (tu dominio dev gratuito) ====================
load_dotenv()

if "ngrok_url" not in st.session_state:
    try:
        authtoken = os.getenv("NGROK_AUTHTOKEN")
        domain = os.getenv("NGROK_DOMAIN")
        if authtoken and domain:
            listener = ngrok.forward(addr=8501, authtoken=authtoken, domain=domain)
            st.session_state.ngrok_url = listener.url()
            print("✅ ¡Túnel ngrok iniciado correctamente!")
            print(f"🌍 URL pública: {listener.url()}")
            print("🔗 Solo las acciones desde este enlace guardarán en historial.json")
        else:
            print("⚠️ No se encontraron NGROK_AUTHTOKEN o NGROK_DOMAIN en el .env")
    except Exception as e:
        print(f"❌ Error al iniciar ngrok: {e}")
# =====================================================================

# ==================== CONFIGURACIÓN ====================
DATA_FILE = "medicamentos.json"
HISTORIAL_FILE = "historial.json"

st.set_page_config(
    page_title="Recordatorio Abuelitos ❤️",
    page_icon="🩺",
    layout="centered"
)

if "email_configured" not in st.session_state:
    st.session_state.email_configured = False
    st.session_state.email_sender = "camerassofia@gmail.com"
    st.session_state.email_receiver = "A01785545@tec.mx"
    st.session_state.email_app_password = "ipfl yqlb nbnr exdw"

    
# ==================== DETECTAR SI VIENE DEL DOMINIO PÚBLICO ====================
def is_from_public_domain():
    """Retorna True SOLO si el usuario entró por el dominio ngrok gratuito"""
    try:
        # Streamlit actual expone el host real
        host = st.context.headers.get("host", "").lower()
        if "ngrok" in host or "ngrok-free.app" in host:
            return True
        # Fallback usando la URL que generó ngrok
        if "ngrok_url" in st.session_state:
            public_host = st.session_state.ngrok_url.split("//")[1].split("/")[0].lower()
            return public_host in host
    except:
        pass
    return False

# ==================== FUNCIONES DE DATOS ====================
def cargar_medicamentos():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def guardar_medicamentos(meds):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(meds, f, ensure_ascii=False, indent=4)

def cargar_historial():
    if os.path.exists(HISTORIAL_FILE):
        with open(HISTORIAL_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def guardar_historial(hist):
    with open(HISTORIAL_FILE, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=4)

def registrar_evento(tipo: str, medicamento: str, exito: bool = None):
    """SOLO guarda si viene del dominio público (ngrok)"""
    if not is_from_public_domain():
        return  # ← NO guarda nada desde localhost
    
    historial = cargar_historial()
    evento = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tipo": tipo,
        "medicamento": medicamento,
        "exito": exito,
        "accedido_desde": "dominio_público_ngrok"
    }
    historial.append(evento)
    guardar_historial(historial)

# ==================== CORREO ====================
def enviar_email(medicamento):
    if not st.session_state.email_configured:
        st.error("⚠️ Configura primero el correo en el sidebar")
        registrar_evento("email_enviado", medicamento['nombre'], exito=False)
        return False
    
    try:
        msg = EmailMessage()
        msg["Subject"] = f"🩺 ¡Hora de tomar! {medicamento['nombre']}"
        msg["From"] = st.session_state.email_sender
        msg["To"] = st.session_state.email_receiver
        msg.set_content(f"""¡Hola! ❤️

Es hora de tomar:

🧴 Medicamento: {medicamento['nombre']}
💊 Dosis: {medicamento['dosis']}
⏰ Hora: {datetime.now().strftime('%H:%M')}

¡No lo olvides! Gracias por cuidarte.

Tu familia ❤️
""")

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(st.session_state.email_sender, st.session_state.email_app_password)
            server.send_message(msg)
        
        registrar_evento("email_enviado", medicamento['nombre'], exito=True)
        return True
    except Exception as e:
        st.error(f"Error enviando correo: {e}")
        registrar_evento("email_enviado", medicamento['nombre'], exito=False)
        return False

# ==================== INTERFAZ ====================
st.title("🩺 Recordatorio de Medicamentos")
st.markdown("### Para abuelitos ❤️ – Versión educativa (datos solo desde dominio público)")

with st.sidebar:
    st.header("⚙️ Configuración")
    
    email_sender = st.text_input(
        "Tu correo Gmail", 
        value=st.session_state.email_sender, 
        key="sender"
    )
    email_receiver = st.text_input(
        "Correo del abuelo", 
        value=st.session_state.email_receiver, 
        key="receiver"
    )
    
    with st.expander("🔐 Configuración segura – App Password"):
        email_app_password = st.text_input(
            "App Password (16 dígitos)", 
            value="", 
            type="password", 
            key="app_pass"
        )
    
    if st.button("Guardar configuración de correo"):
        st.session_state.email_sender = email_sender
        st.session_state.email_receiver = email_receiver
        st.session_state.email_app_password = email_app_password
        st.session_state.email_configured = bool(email_app_password)
        st.success("✅ Configuración guardada (el password queda oculto)")
        st.rerun()

    st.divider()
    
    # Mostrar URL pública
    if "ngrok_url" in st.session_state:
        st.success(f"🌍 App pública:\n{st.session_state.ngrok_url}")
        st.caption("✅ Solo las acciones desde este enlace guardan en historial.json")

    opcion = st.radio("Menú", 
                      ["Inicio", "Agregar medicamento", "Ver todos", "Recordatorios de hoy", "📊 Historial"])

medicamentos = cargar_medicamentos()

# ==================== PÁGINAS ====================
if opcion == "Inicio":
    st.subheader("Bienvenido")
    st.write("Esta app ayuda a recordar los medicamentos del abuelo de forma sencilla y automática.")
    st.image("https://picsum.photos/800/300?random=1", use_container_width=True)
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Medicamentos registrados", len(medicamentos))
    with col2:
        st.metric("Eventos en historial", len(cargar_historial()))

elif opcion == "Agregar medicamento":
    st.subheader("➕ Agregar nuevo medicamento")
    with st.form("agregar_form"):
        nombre = st.text_input("Nombre del medicamento")
        dosis = st.text_input("Dosis (ej: 1 pastilla de 50 mg)")
        horarios = st.text_input("Horarios (separados por coma)", placeholder="08:00, 20:00")
        
        submitted = st.form_submit_button("Guardar medicamento")
        if submitted and nombre and dosis and horarios:
            nuevos_horarios = [h.strip() for h in horarios.split(",")]
            medicamentos.append({
                "nombre": nombre,
                "dosis": dosis,
                "horarios": nuevos_horarios
            })
            guardar_medicamentos(medicamentos)
            st.success(f"✅ {nombre} guardado correctamente!")
            st.rerun()

elif opcion == "Ver todos":
    st.subheader("📋 Todos los medicamentos")
    if not medicamentos:
        st.info("Aún no hay medicamentos. Agrega uno.")
    else:
        for i, med in enumerate(medicamentos):
            with st.expander(f"💊 {med['nombre']} — {med['dosis']}"):
                st.write(f"**Horarios:** {', '.join(med['horarios'])}")
                if st.button("Eliminar", key=f"del_{i}"):
                    del medicamentos[i]
                    guardar_medicamentos(medicamentos)
                    st.success("Eliminado")
                    st.rerun()

elif opcion == "Recordatorios de hoy":
    st.subheader("🕒 Recordatorios de hoy")
    
    if st.button("🔄 Actualizar hora"):
        st.rerun()
    
    ahora = datetime.now()
    st.write(f"**Hora actual:** {ahora.strftime('%H:%M:%S')}  |  **Fecha:** {ahora.strftime('%d/%m/%Y')}")
    
    meds_hoy = cargar_medicamentos()
    if not meds_hoy:
        st.info("No hay medicamentos")
    else:
        for med in meds_hoy:
            st.write(f"### 💊 {med['nombre']} — {med['dosis']}")
            for h in med["horarios"]:
                if h == ahora.strftime("%H:%M"):
                    st.error(f"🚨 ¡ES HORA AHORA! → {h}")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button(f"📧 Enviar correo recordatorio", key=f"send_{med['nombre']}_{h}"):
                            if enviar_email(med):
                                st.success("✅ Correo enviado al abuelo!")
                    with col2:
                        if st.button(f"✅ Yo tomé el medicamento", key=f"tomado_{med['nombre']}_{h}"):
                            registrar_evento("medicamento_tomado", med['nombre'], exito=True)
                            st.success(f"✅ Toma de {med['nombre']} registrada correctamente")
                else:
                    st.info(f"⏰ Próximo: {h}")

elif opcion == "📊 Historial":
    st.subheader("📊 Historial completo de eventos")
    historial = cargar_historial()
    
    if not historial:
        st.info("Aún no hay eventos. Abre la app desde el enlace público y prueba los botones.")
    else:
        historial_ordenado = sorted(historial, key=lambda x: x["timestamp"], reverse=True)
        
        for evento in historial_ordenado:
            emoji = "📧" if evento["tipo"] == "email_enviado" else "💊"
            estado = "✅ Éxito" if evento.get("exito") is True else "❌ Falló" if evento.get("exito") is False else "✅ Confirmado"
            
            with st.expander(f"{emoji} {evento['timestamp']} — {evento['medicamento']}"):
                st.write(f"**Tipo:** {evento['tipo'].replace('_', ' ').title()}")
                st.write(f"**Estado:** {estado}")
                st.write(f"**Accedido desde:** {evento.get('accedido_desde', 'local')}")

# ==================== PIE EDUCATIVO ====================
st.caption("💡 Datos guardados en: `medicamentos.json` y `historial.json`  \n"
           "→ El historial **solo** se escribe cuando alguien entra por el dominio ngrok gratuito.  \n"
           "→ Prueba en localhost vs dominio público para que tus alumnos vean la diferencia en tiempo real.")