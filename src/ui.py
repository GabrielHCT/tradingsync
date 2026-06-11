import streamlit as st


def inject_css():
    st.markdown("""
<style>
.block-container { padding-top: 2rem; padding-bottom: 3rem; }
[data-testid="stAppViewContainer"] {
    background: radial-gradient(circle at top left, rgba(56,189,248,.18), transparent 28%),
                radial-gradient(circle at top right, rgba(168,85,247,.16), transparent 30%),
                linear-gradient(135deg, #020617 0%, #0f172a 48%, #020617 100%);
}
[data-testid="stSidebar"] { background: rgba(2, 6, 23, 0.95); border-right: 1px solid rgba(148, 163, 184, .16); }
h1, h2, h3 { letter-spacing: -0.04em; }
.kpi-card {
    background: linear-gradient(145deg, rgba(15,23,42,.92), rgba(30,41,59,.72));
    border: 1px solid rgba(148,163,184,.20);
    border-radius: 24px; padding: 22px 24px;
    box-shadow: 0 18px 45px rgba(0,0,0,.25);
}
.kpi-label { color: #94a3b8; font-size: 13px; font-weight: 600; text-transform: uppercase; }
.kpi-value { color: #f8fafc; font-size: 32px; font-weight: 900; margin-top: 8px; }
.kpi-sub { color: #cbd5e1; font-size: 13px; margin-top: 6px; }
.login-hero { max-width: 760px; margin: 10vh auto 2rem auto; text-align: center; }
.login-hero h1 {
    font-size: 64px; font-weight: 950; margin-bottom: 0;
    background: linear-gradient(90deg, #38bdf8, #a78bfa, #f472b6);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.login-hero p { color: #cbd5e1; font-size: 18px; }
.login-card {
    max-width: 420px; margin: 0 auto; padding: 28px; border-radius: 24px;
    background: rgba(15,23,42,.78); border: 1px solid rgba(148,163,184,.22);
    box-shadow: 0 25px 70px rgba(0,0,0,.35);
}
</style>
""", unsafe_allow_html=True)


def kpi(label, value, sub=""):
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-sub">{sub}</div>
    </div>
    """, unsafe_allow_html=True)
