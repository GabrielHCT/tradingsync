import streamlit as st
from streamlit_cookies_manager import EncryptedCookieManager
from src.db import get_conn, check_password


cookie_password = st.secrets.get("cookies", {}).get("password", "troque_essa_senha_por_uma_bem_grande_123")
cookies = EncryptedCookieManager(prefix="tradingsync_", password=cookie_password)

if not cookies.ready():
    st.stop()


def ensure_session():
    if "logado" not in st.session_state:
        st.session_state["logado"] = False


def buscar_usuario_por_id(user_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT user_id, nome, username, password_hash, admin, ativo FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone(); conn.close()
    return dict(row) if row else None


def buscar_usuario_por_username(username):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT user_id, nome, username, password_hash, admin, ativo FROM users WHERE username = ?", (username,))
    row = cur.fetchone(); conn.close()
    return dict(row) if row else None


def carregar_login_cookie():
    user_id = cookies.get("user_id")
    if not user_id: return False
    user = buscar_usuario_por_id(user_id)
    if not user or not user.get("ativo"): return False
    st.session_state["logado"] = True
    st.session_state["user_id"] = user["user_id"]
    st.session_state["nome"] = user["nome"]
    st.session_state["admin"] = bool(user["admin"])
    return True


def salvar_login_cookie(user):
    cookies["user_id"] = user["user_id"]; cookies.save()
    st.session_state["logado"] = True
    st.session_state["user_id"] = user["user_id"]
    st.session_state["nome"] = user["nome"]
    st.session_state["admin"] = bool(user["admin"])


def login_screen():
    st.markdown("""
    <div class="login-hero"><h1>Trading Sync</h1><p>Dashboard privado para MT4, MT5, robôs e patrimônio.</p></div>
    """, unsafe_allow_html=True)
    with st.container():
        st.markdown('<div class="login-card">', unsafe_allow_html=True)
        username = st.text_input("Usuário")
        password = st.text_input("Senha", type="password")
        if st.button("Entrar", use_container_width=True):
            user = buscar_usuario_por_username(username)
            if user and user.get("ativo") and check_password(password, user.get("password_hash", "")):
                salvar_login_cookie(user); st.rerun()
            st.error("Usuário ou senha incorretos.")
        st.markdown("</div>", unsafe_allow_html=True)


def require_login():
    ensure_session()
    if st.session_state["logado"]: return
    if carregar_login_cookie(): return
    login_screen(); st.stop()


def logout_button():
    if st.button("Sair", use_container_width=True):
        cookies["user_id"] = ""; cookies.save()
        st.session_state.clear(); st.rerun()
