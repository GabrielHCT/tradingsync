import streamlit as st
import pandas as pd
import plotly.express as px

try:
    from streamlit_autorefresh import st_autorefresh
except Exception:
    st_autorefresh = None

from src.auth import require_login, logout_button
from src.db import init_db
from src.ui import inject_css, kpi
from src.queries import (
    latest_snapshots, snapshots, trades, accounts, open_positions, balance_operations,
    settings_dict, public_user_by_slug, ranking_usuarios, service_status,
)
from src.metrics import preparar_resultado, calcular_metricas, preparar_drawdown_snapshots
from src.robots import seed_robots, listar_robos, salvar_robo
from src.admin import (
    listar_usuarios, salvar_usuario, listar_contas, salvar_conta, listar_robos_admin,
    salvar_robo_admin, listar_ativos, salvar_ativo, listar_configuracoes, salvar_configuracao,
    listar_status_coletores, listar_alertas,
)
from src.alerts import enviar_telegram
from src.exports import exportar_usuario_excel, exportar_usuario_csv_zip, backup_banco


st.set_page_config(page_title="Trading Sync", page_icon="📈", layout="wide")
inject_css()
init_db()
seed_robots()

cfg = settings_dict()
public_slug = st.query_params.get("public")
if isinstance(public_slug, list):
    public_slug = public_slug[0]
public_mode = bool(public_slug)

if not public_mode:
    require_login()

try: refresh_s = int(cfg.get("autorefresh_segundos", "30"))
except Exception: refresh_s = 30
if refresh_s > 0 and st_autorefresh:
    st_autorefresh(interval=refresh_s * 1000, key="tradingsync_refresh")


def aplicar_layout_fig(fig):
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#f8fafc")
    return fig


def dashboard_usuario(user_id, nome, publico=False):
    st.title(f"{'🌐 Página pública' if publico else 'Dashboard'} — {nome}")
    df_snap_latest = latest_snapshots(user_id)
    df_snap = snapshots(user_id)
    df_trades = preparar_resultado(trades(user_id))
    df_positions = open_positions(user_id)

    patrimonio = df_snap_latest["equity"].sum() if not df_snap_latest.empty else 0
    balance = df_snap_latest["balance"].sum() if not df_snap_latest.empty else 0
    lucro_aberto = df_snap_latest["profit_aberto"].sum() if not df_snap_latest.empty else 0
    lucro_fechado = df_trades["resultado"].sum() if not df_trades.empty else 0

    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi("Patrimônio", f"${patrimonio:,.2f}", "Equity consolidado")
    with c2: kpi("Balance", f"${balance:,.2f}", "Saldo fechado")
    with c3: kpi("Lucro Aberto", f"${lucro_aberto:,.2f}", f"{len(df_positions)} posições abertas")
    with c4: kpi("Lucro Fechado", f"${lucro_fechado:,.2f}", f"{len(df_trades)} trades")
    st.divider()

    if not df_snap.empty:
        curva = preparar_drawdown_snapshots(df_snap)
        fig = px.line(curva, x="data_hora", y=["balance", "equity"], title="Balance vs Equity", markers=True)
        st.plotly_chart(aplicar_layout_fig(fig), use_container_width=True)
        col1, col2 = st.columns(2)
        with col1:
            fig = px.area(curva, x="data_hora", y="drawdown_abs", title="Drawdown real por equity")
            st.plotly_chart(aplicar_layout_fig(fig), use_container_width=True)
        with col2:
            if not df_trades.empty:
                diario = df_trades.groupby(df_trades["data_fechamento"].dt.date)["resultado"].sum().reset_index()
                diario.columns = ["Data", "Lucro"]
                fig = px.bar(diario, x="Data", y="Lucro", title="Resultado diário")
                st.plotly_chart(aplicar_layout_fig(fig), use_container_width=True)

    if not publico:
        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Posições abertas")
            st.dataframe(df_positions, use_container_width=True, hide_index=True)
        with col_b:
            st.subheader("Últimas operações")
            st.dataframe(df_trades.head(20), use_container_width=True, hide_index=True)


if public_mode:
    if cfg.get("public_pages_enabled", "1") != "1":
        st.error("Páginas públicas desativadas."); st.stop()
    user_public = public_user_by_slug(public_slug)
    if user_public.empty:
        st.error("Página pública não encontrada."); st.stop()
    row = user_public.iloc[0]
    dashboard_usuario(row["user_id"], row["nome"], publico=True)
    st.stop()


user_id = st.session_state["user_id"]
nome = st.session_state["nome"]

with st.sidebar:
    st.title("📈 Trading Sync")
    st.caption(f"Usuário: {nome}")
    page = st.radio("Menu", ["Dashboard", "Ranking", "Contas", "Posições", "Operações", "Depósitos/Saques", "Robôs", "Estatísticas", "Exportações", "Alertas", "Admin"])
    st.caption(f"Auto-refresh: {refresh_s}s")
    st.divider()
    logout_button()


if page == "Dashboard":
    dashboard_usuario(user_id, nome)

elif page == "Ranking":
    st.title("🏆 Ranking")
    df = ranking_usuarios()
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        fig = px.bar(df, x="nome", y="lucro_fechado", title="Ranking por lucro fechado")
        st.plotly_chart(aplicar_layout_fig(fig), use_container_width=True)

elif page == "Contas":
    st.title("Contas")
    st.dataframe(accounts(user_id), use_container_width=True, hide_index=True)
    st.subheader("Status atual")
    st.dataframe(latest_snapshots(user_id), use_container_width=True, hide_index=True)

elif page == "Posições":
    st.title("📌 Posições abertas")
    df = open_positions(user_id)
    if df.empty: st.info("Nenhuma posição aberta.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        with c1: kpi("Posições", f"{len(df)}", "Total aberto")
        with c2: kpi("Lucro Aberto", f"${df['lucro'].sum():,.2f}", "Soma das posições")
        with c3: kpi("Lotes", f"{df['lote'].sum():,.2f}", "Volume total")
        with c4: kpi("Melhor posição", f"${df['lucro'].max():,.2f}", "Maior lucro aberto")
        st.dataframe(df, use_container_width=True, hide_index=True)

elif page == "Operações":
    st.title("Operações")
    df = preparar_resultado(trades(user_id))
    if df.empty: st.info("Nenhuma operação encontrada.")
    else: st.dataframe(df, use_container_width=True, hide_index=True)

elif page == "Depósitos/Saques":
    st.title("💳 Depósitos, saques, bônus e ajustes")
    df = balance_operations(user_id)
    if df.empty: st.info("Nenhuma movimentação de saldo encontrada.")
    else:
        c1, c2, c3 = st.columns(3)
        with c1: kpi("Entradas", f"${df[df['valor'] > 0]['valor'].sum():,.2f}", "Depósitos / bônus")
        with c2: kpi("Saídas", f"${df[df['valor'] < 0]['valor'].sum():,.2f}", "Saques / ajustes")
        with c3: kpi("Líquido", f"${df['valor'].sum():,.2f}", "Entradas - saídas")
        st.dataframe(df, use_container_width=True, hide_index=True)

elif page == "Robôs":
    st.title("🤖 Robôs")
    df = preparar_resultado(trades(user_id))
    df_robos = listar_robos(user_id)
    with st.expander("Adicionar ou editar robô"):
        c1, c2 = st.columns(2)
        with c1:
            magic = st.text_input("Magic Number", key="user_magic")
            nome_robo = st.text_input("Nome do robô", key="user_nome_robo")
        with c2:
            categoria = st.text_input("Categoria", key="user_categoria")
            ativo_padrao = st.text_input("Ativo padrão", key="user_ativo_padrao")
        observacao = st.text_area("Observação", key="user_obs")
        if st.button("Salvar robô", use_container_width=True):
            if not magic or not nome_robo: st.error("Preencha Magic Number e Nome do robô.")
            else:
                salvar_robo(user_id, magic, nome_robo, categoria, ativo_padrao, observacao)
                st.success("Robô salvo com sucesso."); st.rerun()
    st.dataframe(df_robos, use_container_width=True, hide_index=True)
    if not df.empty:
        resumo = df.groupby(["magic", "robo"]).agg(lucro=("resultado", "sum"), trades=("ticket", "count"), media=("resultado", "mean")).reset_index().sort_values("lucro", ascending=False)
        st.dataframe(resumo, use_container_width=True, hide_index=True)

elif page == "Estatísticas":
    st.title("📊 Estatísticas avançadas")
    df = preparar_resultado(trades(user_id))
    df_snap = snapshots(user_id)
    if df.empty: st.info("Nenhuma operação encontrada."); st.stop()
    metricas = calcular_metricas(df)
    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi("Lucro Total", f"${metricas['lucro_total']:,.2f}", "Resultado líquido")
    with c2: kpi("Win Rate", f"{metricas['win_rate']:.2f}%", "Taxa de acerto")
    with c3: kpi("Profit Factor", f"{metricas['profit_factor']:.2f}", "Ganhos / perdas")
    with c4: kpi("Drawdown", f"${metricas['drawdown']:,.2f}", "Por trades")
    df = df.sort_values("data_fechamento")
    df["lucro_acumulado"] = df["resultado"].cumsum()
    fig = px.line(df, x="data_fechamento", y="lucro_acumulado", title="Curva de lucro acumulado", markers=True)
    st.plotly_chart(aplicar_layout_fig(fig), use_container_width=True)
    if not df_snap.empty:
        curva = preparar_drawdown_snapshots(df_snap)
        fig = px.area(curva, x="data_hora", y="drawdown_pct", title="Drawdown % por equity")
        st.plotly_chart(aplicar_layout_fig(fig), use_container_width=True)

elif page == "Exportações":
    st.title("📦 Exportações e Backup")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Gerar Excel", use_container_width=True):
            path = exportar_usuario_excel(user_id)
            st.success("Excel gerado.")
            st.markdown(f"[Baixar Excel](sandbox:/{path.as_posix()})")
    with col2:
        if st.button("Gerar CSV ZIP", use_container_width=True):
            path = exportar_usuario_csv_zip(user_id)
            st.success("ZIP gerado.")
            st.markdown(f"[Baixar ZIP](sandbox:/{path.as_posix()})")
    with col3:
        if st.button("Backup do banco", use_container_width=True):
            path = backup_banco()
            st.success("Backup gerado.")
            st.markdown(f"[Baixar backup](sandbox:/{path.as_posix()})")

elif page == "Alertas":
    st.title("🚨 Alertas")
    st.dataframe(listar_alertas(), use_container_width=True, hide_index=True)
    if st.button("Enviar teste no Telegram"):
        ok = enviar_telegram("Teste do TradingSync ✅")
        st.success("Enviado com sucesso.") if ok else st.error("Não enviado. Configure telegram_bot_token e telegram_chat_id.")

elif page == "Admin":
    st.title("⚙️ Admin")
    if not st.session_state.get("admin", False):
        st.warning("Acesso restrito."); st.stop()
    aba = st.tabs(["👤 Usuários", "💰 Contas", "🤖 Robôs", "📈 Ativos", "⚙️ Configurações", "🖥️ Serviços", "📜 Logs", "🚨 Alertas"])
    with aba[0]:
        st.subheader("Usuários")
        with st.expander("Adicionar ou editar usuário"):
            c1, c2 = st.columns(2)
            with c1:
                novo_user_id = st.text_input("ID do usuário", key="admin_user_id")
                novo_nome = st.text_input("Nome", key="admin_nome")
                novo_username = st.text_input("Login")
            with c2:
                nova_senha = st.text_input("Senha nova", type="password")
                novo_admin = st.checkbox("Administrador")
                novo_ativo = st.checkbox("Ativo", value=True)
                novo_publico = st.checkbox("Página pública")
                public_slug = st.text_input("Slug público", key="admin_slug")
            if st.button("Salvar usuário", use_container_width=True):
                salvar_usuario(novo_user_id, novo_nome, novo_username, nova_senha, novo_admin, novo_ativo, novo_publico, public_slug)
                st.success("Usuário salvo."); st.rerun()
        st.dataframe(listar_usuarios(), use_container_width=True, hide_index=True)
    with aba[1]:
        st.subheader("Contas")
        usuarios_df = listar_usuarios()
        usuarios_lista = usuarios_df["user_id"].tolist() if not usuarios_df.empty else []
        with st.expander("Adicionar ou editar conta"):
            c1, c2, c3 = st.columns(3)
            with c1:
                account_id = st.text_input("ID da conta")
                conta_user_id = st.selectbox("Usuário", usuarios_lista)
                corretora = st.text_input("Corretora")
                plataforma = st.selectbox("Plataforma", ["MT5", "MT4"])
            with c2:
                apelido = st.text_input("Apelido")
                moeda = st.text_input("Moeda", value="USD")
                tipo_conta = st.selectbox("Tipo da conta", ["NORMAL", "CENT"])
                money_multiplier = st.number_input("Multiplicador monetário", min_value=0.000001, value=0.01 if tipo_conta == "CENT" else 1.0, format="%.6f")
            with c3:
                terminal_path = st.text_input("Caminho do terminal")
                login_conta = st.text_input("Login da conta")
                senha_conta = st.text_input("Senha da conta", type="password")
                servidor = st.text_input("Servidor")
                conta_ativa = st.checkbox("Conta ativa", value=True)
                conta_publica = st.checkbox("Conta pública")
            if st.button("Salvar conta", use_container_width=True):
                salvar_conta(account_id, conta_user_id, corretora, plataforma, apelido, moeda, tipo_conta, money_multiplier, terminal_path, login_conta, senha_conta, servidor, conta_ativa, conta_publica)
                st.success("Conta salva."); st.rerun()
        st.dataframe(listar_contas(), use_container_width=True, hide_index=True)
    with aba[2]:
        st.subheader("Robôs")
        usuarios_df = listar_usuarios()
        usuarios_lista = usuarios_df["user_id"].tolist() if not usuarios_df.empty else []
        with st.expander("Adicionar ou editar robô"):
            robo_user_id = st.selectbox("Usuário do robô", usuarios_lista)
            magic = st.text_input("Magic Number", key="user_magic")
            nome_robo = st.text_input("Nome do robô", key="user_nome_robo")
            categoria = st.text_input("Categoria", key="user_categoria")
            ativo_padrao = st.text_input("Ativo padrão", key="user_ativo_padrao")
            observacao = st.text_area("Observação", key="user_obs")
            if st.button("Salvar robô no Admin", use_container_width=True):
                salvar_robo_admin(robo_user_id, magic, nome_robo, categoria, ativo_padrao, observacao)
                st.success("Robô salvo."); st.rerun()
        st.dataframe(listar_robos_admin(), use_container_width=True, hide_index=True)
    with aba[3]:
        st.subheader("Ativos")
        with st.expander("Adicionar ou editar ativo"):
            simbolo = st.text_input("Símbolo", key="ativo_simbolo")
            nome_ativo = st.text_input("Nome", key="ativo_nome")
            categoria_ativo = st.text_input("Categoria", key="ativo_categoria")
            obs_ativo = st.text_area("Observação do ativo", key="ativo_obs")
            if st.button("Salvar ativo", use_container_width=True):
                salvar_ativo(simbolo, nome_ativo, categoria_ativo, obs_ativo)
                st.success("Ativo salvo."); st.rerun()
        st.dataframe(listar_ativos(), use_container_width=True, hide_index=True)
    with aba[4]:
        st.subheader("Configurações")
        with st.expander("Adicionar ou editar configuração"):
            chave = st.text_input("Chave", key="cfg_chave")
            valor = st.text_input("Valor", key="cfg_valor")
            descricao = st.text_area("Descrição", key="cfg_desc")
            if st.button("Salvar configuração", use_container_width=True):
                salvar_configuracao(chave, valor, descricao)
                st.success("Configuração salva."); st.rerun()
        st.dataframe(listar_configuracoes(), use_container_width=True, hide_index=True)
    with aba[5]:
        st.subheader("Status dos serviços")
        st.dataframe(service_status(), use_container_width=True, hide_index=True)
    with aba[6]:
        st.subheader("Logs dos coletores")
        st.dataframe(listar_status_coletores(), use_container_width=True, hide_index=True)
    with aba[7]:
        st.subheader("Alertas")
        st.dataframe(listar_alertas(), use_container_width=True, hide_index=True)
