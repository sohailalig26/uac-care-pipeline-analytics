"""
UAC Care Pipeline Analytics — Interactive Streamlit Dashboard
Reframes the HHS Unaccompanied Alien Children (UAC) Program dataset
from capacity monitoring to process efficiency and outcome evaluation.

Run locally:
    pip install -r requirements.txt
    streamlit run uac_pipeline_dashboard_app.py
"""

from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from uac_pipeline_utils import (
    DEFAULT_CSV_NAME,
    find_backlog_streaks,
    load_and_prepare_data,
)

load_and_prepare_data = st.cache_data(load_and_prepare_data)

st.set_page_config(
    page_title="UAC Care Pipeline Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Palette aligned with research deliverables
NAVY = "#1B365D"
TEAL = "#0F766E"
AMBER = "#D97706"
RED = "#B91C1C"
SLATE = "#64748B"

st.markdown(
    """
    <style>
      .metric-card {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #1B365D;
        border-radius: 6px;
        padding: 12px 14px;
      }
      .alert-banner-red {
        background: #FEF2F2;
        border-left: 4px solid #B91C1C;
        padding: 10px 14px;
        border-radius: 4px;
        color: #7F1D1D;
        margin-bottom: 8px;
      }
      .alert-banner-amber {
        background: #FFFBEB;
        border-left: 4px solid #D97706;
        padding: 10px 14px;
        border-radius: 4px;
        color: #78350F;
        margin-bottom: 8px;
      }
      .alert-banner-ok {
        background: #F0FDFA;
        border-left: 4px solid #0F766E;
        padding: 10px 14px;
        border-radius: 4px;
        color: #134E4A;
        margin-bottom: 8px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------- SIDEBAR: DATA & CONTROLS ----------------
st.sidebar.title("Pipeline Controls")
uploaded = st.sidebar.file_uploader("Upload UAC CSV", type=["csv"])

default_path = Path(__file__).parent / DEFAULT_CSV_NAME
if uploaded is not None:
    try:
        df_all, meta = load_and_prepare_data(uploaded)
    except (ValueError, pd.errors.ParserError) as exc:
        st.error(f"Could not load the uploaded CSV: {exc}")
        st.stop()
elif default_path.exists():
    try:
        df_all, meta = load_and_prepare_data(default_path)
    except (ValueError, pd.errors.ParserError) as exc:
        st.error(f"Could not load `{DEFAULT_CSV_NAME}`: {exc} Upload a valid CSV in the sidebar.")
        st.stop()
else:
    st.error(
        f"Upload `{DEFAULT_CSV_NAME}` in the sidebar (or place it alongside this script) to launch the dashboard."
    )
    st.stop()

st.sidebar.caption(
    f"Loaded **{meta['valid_rows']:,}** valid reporting days "
    f"({meta['dropped_blank_rows']:,} blank rows dropped)."
)

# Date range preset & picker
preset = st.sidebar.radio("Timeframe Preset", ["All Data", "2023", "2024", "2025", "Custom"], horizontal=True)
min_d = meta["date_min"].date()
max_d = meta["date_max"].date()

if preset == "2023":
    start_d, end_d = max(min_d, pd.Timestamp("2023-01-01").date()), min(max_d, pd.Timestamp("2023-12-31").date())
elif preset == "2024":
    start_d, end_d = max(min_d, pd.Timestamp("2024-01-01").date()), min(max_d, pd.Timestamp("2024-12-31").date())
elif preset == "2025":
    start_d, end_d = max(min_d, pd.Timestamp("2025-01-01").date()), min(max_d, pd.Timestamp("2025-12-31").date())
elif preset == "Custom":
    sel = st.sidebar.date_input("Select Date Range", value=(min_d, max_d), min_value=min_d, max_value=max_d)
    if isinstance(sel, tuple) and len(sel) == 2:
        start_d, end_d = sel
    elif isinstance(sel, (tuple, list)) and len(sel) == 1:
        start_d = end_d = sel[0]
    else:
        start_d, end_d = min_d, max_d
else:
    start_d, end_d = min_d, max_d

df = df_all[(df_all["date"].dt.date >= start_d) & (df_all["date"].dt.date <= end_d)].copy()
if df.empty:
    st.warning("No reporting dates fall inside the selected date range.")
    st.stop()

st.sidebar.markdown("---")
st.sidebar.subheader("Metric & Smoothing Toggles")
ratio_mode = st.sidebar.toggle("Ratio-Based Efficiency View", value=True)
roll_window = st.sidebar.slider("Rolling Window (reporting days)", min_value=3, max_value=30, value=7)

st.sidebar.markdown("---")
st.sidebar.subheader("Alert Thresholds")
ter_threshold = st.sidebar.slider("Min Transfer Efficiency Ratio (TER)", 0.10, 1.20, 0.45, 0.05)
de_threshold_pct = st.sidebar.slider("Min Discharge Effectiveness (%)", 0.2, 5.0, 1.5, 0.1)
backlog_pct_threshold = st.sidebar.slider("Max Backlog-Day Share (%)", 5, 60, 20, 5)

# Rolling calculations on filtered window
df["ter_roll"] = df["transfer_eff_ratio"].rolling(roll_window, min_periods=2).mean()
df["de_roll_pct"] = (df["discharge_eff"] * 100.0).rolling(roll_window, min_periods=2).mean()
df["net_flow_roll"] = df["net_flow"].rolling(roll_window, min_periods=2).mean()

# ---------------- HEADER & KPI STRIP ----------------
st.title("UAC Care Pipeline Efficiency Dashboard")
st.caption(
    f"Reporting window: **{start_d.strftime('%b %d, %Y')} – {end_d.strftime('%b %d, %Y')}** "
    f"({len(df):,} observations; note: reporting excludes Saturdays and most Fridays)."
)

ter_mean = float(df["transfer_eff_ratio"].mean())
de_mean_pct = float(df["discharge_eff"].mean() * 100.0)
total_app = float(df["cbp_apprehended"].sum())
total_trans = float(df["cbp_transferred"].sum())
total_disch = float(df["hhs_discharged"].sum())
throughput_pct = (100.0 * total_disch / total_app) if total_app > 0 else np.nan
backlog_day_pct = float((df["net_flow"] > 0).mean() * 100.0)
de_cv = float(df["discharge_eff"].std() / df["discharge_eff"].mean()) if df["discharge_eff"].mean() > 0 else np.nan
stability_score = (100.0 / (1.0 + de_cv)) if pd.notna(de_cv) else np.nan

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(
    "Transfer Efficiency (TER)",
    f"{ter_mean:.2f}" if pd.notna(ter_mean) else "N/A",
    delta=f"{ter_mean - ter_threshold:+.2f} vs alert" if pd.notna(ter_mean) else None,
)
k2.metric(
    "Discharge Effectiveness",
    f"{de_mean_pct:.2f}%" if pd.notna(de_mean_pct) else "N/A",
    delta=f"{de_mean_pct - de_threshold_pct:+.2f}% vs alert" if pd.notna(de_mean_pct) else None,
)
k3.metric("Pipeline Throughput", f"{throughput_pct:.1f}%" if pd.notna(throughput_pct) else "N/A")
k4.metric("Backlog-Growth Days", f"{backlog_day_pct:.1f}%", delta=f"{backlog_pct_threshold - backlog_day_pct:+.1f}pp buffer")
k5.metric("Outcome Stability Score", f"{stability_score:.1f} / 100" if pd.notna(stability_score) else "N/A")

# ---------------- THRESHOLD ALERTS ----------------
alerts_triggered = []
if ter_mean < ter_threshold:
    alerts_triggered.append(("red", f"TER Alert: Mean Transfer Efficiency ({ter_mean:.2f}) is below threshold ({ter_threshold:.2f})."))
if de_mean_pct < de_threshold_pct:
    alerts_triggered.append(("red", f"Discharge Alert: Mean Discharge Effectiveness ({de_mean_pct:.2f}%) is below threshold ({de_threshold_pct:.2f}%)."))
if backlog_day_pct > backlog_pct_threshold:
    alerts_triggered.append(("amber", f"Backlog Alert: Inflows exceeded discharges on {backlog_day_pct:.1f}% of reporting days (above {backlog_pct_threshold}% limit)."))
if pd.isna(ter_mean) or pd.isna(de_mean_pct) or pd.isna(throughput_pct):
    alerts_triggered.append(("amber", "One or more efficiency metrics are unavailable because required denominators are zero or missing."))

if alerts_triggered:
    for level, msg in alerts_triggered:
        cls = "alert-banner-red" if level == "red" else "alert-banner-amber"
        st.markdown(f'<div class="{cls}"><strong>ALERT:</strong> {msg}</div>', unsafe_allow_html=True)
else:
    st.markdown(
        '<div class="alert-banner-ok"><strong>All Pipeline Thresholds Healthy:</strong> '
        "TER, Discharge Effectiveness, and Backlog-Day Share are within configured limits.</div>",
        unsafe_allow_html=True,
    )

st.caption(
    "Data caveat for all charts: source reporting omits Saturdays and most Fridays; "
    "these are reporting observations, not a complete daily census."
)

# ---------------- TABS ----------------
tab1, tab2, tab3, tab4 = st.tabs([
    "1. Care Pipeline Flow",
    "2. Transfer & Discharge Efficiency",
    "3. Bottleneck Detection",
    "4. Trends, Stability & Data",
])

with tab1:
    st.subheader("Stage-to-Stage Pipeline Flow")
    c_left, c_right = st.columns([1.05, 1.35])

    with c_left:
        # Sankey diagram summarizing cumulative reporting-day flows
        avg_cbp = float(df["cbp_custody"].mean())
        avg_hhs = float(df["hhs_care"].mean())
        fig_sankey = go.Figure(
            data=[
                go.Sankey(
                    node=dict(
                        pad=18,
                        thickness=22,
                        line=dict(color="white", width=1),
                        label=[
                            f"CBP Apprehensions\n({int(total_app):,})",
                            f"CBP Custody\n(Avg {avg_cbp:,.0f})",
                            f"CBP→HHS Transfers\n({int(total_trans):,})",
                            f"HHS Active Care\n(Avg {avg_hhs:,.0f})",
                            f"Sponsor Discharges\n({int(total_disch):,})",
                        ],
                        color=[AMBER, "#B45309", TEAL, NAVY, "#0284C7"],
                        hovertemplate="%{label}<extra></extra>",
                    ),
                    link=dict(
                        source=[0, 1, 2, 3],
                        target=[1, 2, 3, 4],
                        value=[max(total_app, 1), max(total_trans, 1), max(total_trans, 1), max(total_disch, 1)],
                        color=["rgba(217,119,6,0.28)", "rgba(15,118,110,0.28)", "rgba(27,54,93,0.25)", "rgba(2,132,199,0.28)"],
                        hovertemplate="%{source.label} → %{target.label}<br>Reported flow: %{value:,.0f}<extra></extra>",
                    ),
                )
            ]
        )
        fig_sankey.update_layout(
            title="Cumulative Flow Snapshot (Selected Period)",
            height=360,
            margin=dict(l=10, r=10, t=42, b=10),
        )
        st.plotly_chart(fig_sankey, use_container_width=True)
        st.caption("Note: Flows reflect reported dates only; cumulative exits can exceed reported entries because Friday/Saturday snapshots are omitted.")

    with c_right:
        fig_load = make_subplots(specs=[[{"secondary_y": True}]])
        fig_load.add_trace(
            go.Scatter(
                x=df["date"], y=df["hhs_care"],
                name="HHS Active Care Load",
                line=dict(color=NAVY, width=2),
                fill="tozeroy", fillcolor="rgba(27,54,93,0.12)",
                hovertemplate="%{x|%b %d, %Y}<br>Children in HHS care: %{y:,.0f}<extra></extra>",
            ),
            secondary_y=False,
        )
        fig_load.add_trace(
            go.Scatter(
                x=df["date"], y=df["cbp_custody"],
                name="CBP Custody Load",
                line=dict(color=AMBER, width=1.6),
                hovertemplate="%{x|%b %d, %Y}<br>Children in CBP custody: %{y:,.0f}<extra></extra>",
            ),
            secondary_y=True,
        )
        fig_load.update_layout(
            title="Active Custody Load Over Time",
            height=360,
            hovermode="x unified",
            margin=dict(l=10, r=10, t=48, b=58),
            legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="center", x=0.5),
        )
        fig_load.update_xaxes(title_text="Reporting date")
        fig_load.update_yaxes(title_text="Children in HHS Care", secondary_y=False)
        fig_load.update_yaxes(title_text="Children in CBP Custody", secondary_y=True)
        st.plotly_chart(fig_load, use_container_width=True)

with tab2:
    st.subheader("Transfer & Discharge Efficiency Panels")
    if ratio_mode:
        col_a, col_b = st.columns(2)
        with col_a:
            fig_ter = go.Figure()
            fig_ter.add_trace(go.Scatter(x=df["date"], y=df["transfer_eff_ratio"], name="Daily TER", line=dict(color=TEAL, width=0.8), opacity=0.35, hovertemplate="%{x|%b %d, %Y}<br>Daily TER: %{y:.3f}<extra></extra>"))
            fig_ter.add_trace(go.Scatter(x=df["date"], y=df["ter_roll"], name=f"{roll_window}-Obs Mean", line=dict(color=TEAL, width=2.3), hovertemplate="%{x|%b %d, %Y}<br>Rolling mean TER: %{y:.3f}<extra></extra>"))
            fig_ter.add_hline(y=ter_threshold, line_dash="dash", line_color=RED, annotation_text=f"Alert ({ter_threshold:.2f})")
            fig_ter.update_layout(title="Transfer Efficiency Ratio (Transfers ÷ CBP Custody)", height=360, margin=dict(l=10, r=10, t=48, b=58), hovermode="x unified", legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="center", x=0.5))
            fig_ter.update_xaxes(title_text="Reporting date")
            fig_ter.update_yaxes(title_text="Transfers ÷ CBP custody")
            st.plotly_chart(fig_ter, use_container_width=True)

        with col_b:
            fig_de = go.Figure()
            fig_de.add_trace(go.Scatter(x=df["date"], y=df["discharge_eff"] * 100, name="Daily DE (%)", line=dict(color=NAVY, width=0.8), opacity=0.35, hovertemplate="%{x|%b %d, %Y}<br>Daily discharge effectiveness: %{y:.2f}%<extra></extra>"))
            fig_de.add_trace(go.Scatter(x=df["date"], y=df["de_roll_pct"], name=f"{roll_window}-Obs Mean (%)", line=dict(color=NAVY, width=2.3), hovertemplate="%{x|%b %d, %Y}<br>Rolling discharge effectiveness: %{y:.2f}%<extra></extra>"))
            fig_de.add_hline(y=de_threshold_pct, line_dash="dash", line_color=RED, annotation_text=f"Alert ({de_threshold_pct:.1f}%)")
            fig_de.update_layout(title="Discharge Effectiveness (Discharges ÷ HHS Care, %)", height=360, margin=dict(l=10, r=10, t=48, b=58), hovermode="x unified", legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="center", x=0.5))
            fig_de.update_xaxes(title_text="Reporting date")
            fig_de.update_yaxes(title_text="Discharges ÷ HHS care (%)")
            st.plotly_chart(fig_de, use_container_width=True)
    else:
        fig_vol = go.Figure()
        fig_vol.add_trace(go.Scatter(x=df["date"], y=df["cbp_transferred"], name="Transfers Out of CBP", line=dict(color=TEAL, width=1.8), hovertemplate="%{x|%b %d, %Y}<br>CBP transfers: %{y:,.0f}<extra></extra>"))
        fig_vol.add_trace(go.Scatter(x=df["date"], y=df["hhs_discharged"], name="Discharges from HHS", line=dict(color=NAVY, width=1.8), hovertemplate="%{x|%b %d, %Y}<br>HHS discharges: %{y:,.0f}<extra></extra>"))
        fig_vol.update_layout(title="Raw Daily Transition Volumes (Toggle Ratio View in Sidebar)", height=390, hovermode="x unified", margin=dict(l=10, r=10, t=48, b=58), legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="center", x=0.5))
        fig_vol.update_xaxes(title_text="Reporting date")
        fig_vol.update_yaxes(title_text="Children per reporting observation")
        st.plotly_chart(fig_vol, use_container_width=True)

with tab3:
    st.subheader("Bottleneck Detection & Backlog Accumulation")
    monthly = (
        df.groupby("year_month", as_index=False)
        .agg(
            days=("date", "count"),
            apprehended_mean=("cbp_apprehended", "mean"),
            discharged_mean=("hhs_discharged", "mean"),
            net_flow_sum=("net_flow", "sum"),
        )
    )
    monthly["net_flow_daily"] = monthly["net_flow_sum"] / monthly["days"]

    fig_bn = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1, row_heights=[0.55, 0.45])
    fig_bn.add_trace(go.Scatter(x=monthly["year_month"], y=monthly["apprehended_mean"], name="Avg Daily Inflow", line=dict(color=AMBER, width=2.2), mode="lines+markers", hovertemplate="Month: %{x}<br>Avg daily inflow: %{y:,.1f}<extra></extra>"), row=1, col=1)
    fig_bn.add_trace(go.Scatter(x=monthly["year_month"], y=monthly["discharged_mean"], name="Avg Daily Discharges", line=dict(color=TEAL, width=2.2), mode="lines+markers", hovertemplate="Month: %{x}<br>Avg daily discharges: %{y:,.1f}<extra></extra>"), row=1, col=1)
    bar_colors = [RED if v > 0 else TEAL for v in monthly["net_flow_daily"]]
    fig_bn.add_trace(go.Bar(x=monthly["year_month"], y=monthly["net_flow_daily"], name="Net Flow/Day (+ Backlog)", marker_color=bar_colors, hovertemplate="Month: %{x}<br>Net flow per reporting day: %{y:,.1f}<extra></extra>"), row=2, col=1)
    fig_bn.add_hline(y=0, line_color="#334155", line_width=1, row=2, col=1)
    fig_bn.update_layout(height=470, title="Monthly Inflow vs. Sponsor Discharges & Net Backlog Balance", hovermode="x unified", margin=dict(l=10, r=10, t=48, b=58), legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5))
    fig_bn.update_xaxes(title_text="Reporting month", row=2, col=1)
    fig_bn.update_yaxes(title_text="Children per reporting day", row=1, col=1)
    fig_bn.update_yaxes(title_text="Net flow per reporting day", row=2, col=1)
    st.plotly_chart(fig_bn, use_container_width=True)

    streaks_df = find_backlog_streaks(df)
    st.markdown("#### Longest Sustained Backlog Streaks (Inflow > Discharges)")
    if not streaks_df.empty:
        st.dataframe(streaks_df.head(10), use_container_width=True, hide_index=True)
    else:
        st.info("No backlog streaks occurred within the selected date range.")

with tab4:
    st.subheader("Temporal Patterns, Outcome Stability & Raw Data")
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    dow_df = (
        df.groupby("dow", as_index=False)
        .agg(
            obs=("date", "count"),
            ter_mean=("transfer_eff_ratio", "mean"),
            de_mean_pct=("discharge_eff", lambda s: s.mean() * 100.0),
            discharged_mean=("hhs_discharged", "mean"),
        )
    )
    dow_df["dow"] = pd.Categorical(dow_df["dow"], categories=dow_order, ordered=True)
    dow_df = dow_df.sort_values("dow")

    col1, col2 = st.columns(2)
    with col1:
        fig_dow = px.bar(
            dow_df, x="dow", y="discharged_mean", text="obs",
            color_discrete_sequence=[TEAL],
            labels={"dow": "Day of Week", "discharged_mean": "Avg Daily Discharges", "obs": "Reporting Days"},
            title="Avg Daily Discharges by Reporting Day (labels = obs count)",
        )
        fig_dow.update_traces(
            texttemplate="n=%{text}",
            textposition="outside",
            hovertemplate="Day: %{x}<br>Avg daily discharges: %{y:,.1f}<br>Reporting observations: %{customdata}<extra></extra>",
            customdata=dow_df["obs"],
        )
        fig_dow.update_layout(height=340, margin=dict(l=10, r=10, t=44, b=10))
        st.plotly_chart(fig_dow, use_container_width=True)

    with col2:
        corr_cols = ["cbp_apprehended", "cbp_custody", "cbp_transferred", "hhs_care", "hhs_discharged", "transfer_eff_ratio", "discharge_eff"]
        corr = df[corr_cols].corr().round(2)
        fig_corr = px.imshow(
            corr, text_auto=True, color_continuous_scale="Tealrose", zmin=-1, zmax=1,
            title="Correlation Matrix: Volumes & Efficiency Ratios",
        )
        fig_corr.update_xaxes(title_text="KPI")
        fig_corr.update_yaxes(title_text="KPI")
        fig_corr.update_traces(hovertemplate="KPI: %{x}<br>KPI: %{y}<br>Correlation: %{z:.2f}<extra></extra>")
        fig_corr.update_layout(height=340, margin=dict(l=10, r=10, t=44, b=10))
        st.plotly_chart(fig_corr, use_container_width=True)

    st.markdown("#### Download Filtered Dataset with Derived KPIs")
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Filtered KPI Dataset (CSV)",
        data=csv_bytes,
        file_name="uac_filtered_pipeline_metrics.csv",
        mime="text/csv",
    )
    with st.expander("Preview Filtered Records"):
        st.dataframe(df.head(50), use_container_width=True, hide_index=True)