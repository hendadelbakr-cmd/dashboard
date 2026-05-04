import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import re

st.set_page_config(page_title="Capital Med Ph 1 – Project Dashboard", layout="wide", page_icon="🏗️")

# ─── Custom CSS ────────────────────────────────────────────────────
st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 2rem; }
.stMetric { background: #f8fafc; border-radius: 10px; padding: 1rem; border-left: 4px solid #2563eb; }
</style>
""", unsafe_allow_html=True)

# ─── Data Loading ──────────────────────────────────────────────────
@st.cache_data
def load_data():
    df = pd.read_excel("P_M_19-4.xlsx", header=1)
    df.columns = [
        'col0','col1','col2','Activity Name','Planned Duration','Budgeted Units',
        'Remaining Duration','BL Project Start','BL Project Finish','Start','Finish',
        'Schedule % Complete','Activity % Complete','Duration % Complete',
        'Units % Complete','Physical % Complete','Variance BL Duration',
        'Variance BL Finish Date','Total Float'
    ]
    df = df.dropna(subset=['Activity Name'])
    df = df[df['Activity Name'] != 'Activity Name']

    df['Level'] = df['Activity Name'].apply(
        lambda x: (len(x) - len(x.lstrip())) // 2 + 1 if isinstance(x, str) else 1)
    df['Activity Name'] = df['Activity Name'].str.strip()

    def parse_days(val):
        if pd.isna(val): return None
        m = re.match(r'(-?\d+)d', str(val))
        return int(m.group(1)) if m else None

    for col in ['Planned Duration','Remaining Duration','Variance BL Duration',
                'Variance BL Finish Date','Total Float']:
        df[col+'_num'] = df[col].apply(parse_days)

    for col in ['Duration % Complete','Units % Complete','Budgeted Units']:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    df['BL Project Start']  = pd.to_datetime(df['BL Project Start'],  errors='coerce')
    df['BL Project Finish'] = pd.to_datetime(df['BL Project Finish'], errors='coerce')
    df['Start']  = pd.to_datetime(df['Start'],  errors='coerce')
    df['Finish'] = pd.to_datetime(df['Finish'], errors='coerce')

    def classify(row):
        f = row['Total Float_num']
        if f is None: return 'Unknown'
        if f < 0:   return '🔴 Critical'
        if f <= 5:  return '🟠 Near-Critical'
        if row['Variance BL Finish Date_num'] and row['Variance BL Finish Date_num'] < 0:
            return '🟡 Delayed'
        return '🟢 On Track'

    df['Status'] = df.apply(classify, axis=1)
    return df

df = load_data()

# leaf-level rows (exclude summary bands) – Level >= 5
leaf = df[(df['Level'] >= 5) & (df['Budgeted Units'].notna()) & (df['Budgeted Units'] > 0)].copy()
# main WBS categories = Level 3
categories = df[df['Level'] == 3].copy()

# ─── Sidebar ───────────────────────────────────────────────────────
st.sidebar.image("https://img.icons8.com/color/96/000000/construction.png", width=60)
st.sidebar.title("Filters")

all_statuses = ['🔴 Critical', '🟠 Near-Critical', '🟡 Delayed', '🟢 On Track', 'Unknown']
chosen_status = st.sidebar.multiselect("Activity Status", all_statuses, default=all_statuses)

float_range = st.sidebar.slider("Total Float (days)", -30, 80, (-30, 80))
unit_pct = st.sidebar.slider("Min Units % Complete", 0, 100, 0)

def apply_filters(data):
    d = data.copy()
    d = d[d['Status'].isin(chosen_status)]
    d = d[d['Total Float_num'].between(float_range[0], float_range[1], inclusive='both') |
          d['Total Float_num'].isna()]
    d = d[d['Units % Complete'].fillna(0) >= unit_pct / 100]
    return d

filtered = apply_filters(leaf)

# ─── Header ────────────────────────────────────────────────────────
st.title("🏗️ Capital Med Ph 1 — Project Control Dashboard")
st.caption("Based on P6 schedule export · Baseline: 01-Mar-2026 → 02-Jul-2026")

st.divider()

# ─── KPI Row ───────────────────────────────────────────────────────
total_acts   = len(df[df['Level'] >= 5])
critical_cnt = len(df[(df['Level'] >= 5) & (df['Status'] == '🔴 Critical')])
delay_days   = df[df['Level'] == 1]['Variance BL Finish Date_num'].iloc[0]
overall_pct  = df[df['Level'] == 1]['Units % Complete'].iloc[0] * 100
overall_dur  = df[df['Level'] == 1]['Duration % Complete'].iloc[0] * 100

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Activities",   f"{total_acts}")
k2.metric("🔴 Critical",         f"{critical_cnt}", delta=f"{round(critical_cnt/total_acts*100,1)}% of total", delta_color="inverse")
k3.metric("Project Delay",      f"{abs(delay_days)} days" if delay_days and delay_days < 0 else "On time",
          delta=f"{delay_days}d vs baseline", delta_color="inverse")
k4.metric("Units % Complete",   f"{overall_pct:.1f}%")
k5.metric("Duration % Complete",f"{overall_dur:.1f}%")

st.divider()

# ─── Row 1: Status Donut + Float Distribution ──────────────────────
c1, c2 = st.columns(2)

with c1:
    st.subheader("Activity Status Breakdown")
    status_counts = df[df['Level'] >= 5]['Status'].value_counts().reset_index()
    status_counts.columns = ['Status', 'Count']
    color_map = {
        '🔴 Critical': '#ef4444',
        '🟠 Near-Critical': '#f97316',
        '🟡 Delayed': '#eab308',
        '🟢 On Track': '#22c55e',
        'Unknown': '#94a3b8'
    }
    fig_donut = px.pie(
        status_counts, names='Status', values='Count', hole=0.55,
        color='Status', color_discrete_map=color_map
    )
    fig_donut.update_traces(textposition='outside', textinfo='percent+label')
    fig_donut.update_layout(showlegend=False, margin=dict(t=20, b=20, l=20, r=20), height=320)
    st.plotly_chart(fig_donut, use_container_width=True)

with c2:
    st.subheader("Total Float Distribution")
    float_data = df[(df['Level'] >= 5) & df['Total Float_num'].notna()]
    fig_hist = px.histogram(
        float_data, x='Total Float_num', nbins=30, color='Status',
        color_discrete_map=color_map,
        labels={'Total Float_num': 'Total Float (days)', 'count': 'Activities'},
    )
    fig_hist.add_vline(x=0, line_dash='dash', line_color='red', annotation_text='Critical threshold')
    fig_hist.update_layout(height=320, margin=dict(t=20, b=20, l=20, r=20),
                           bargap=0.05, showlegend=False)
    st.plotly_chart(fig_hist, use_container_width=True)

# ─── Row 2: WBS Category Progress ─────────────────────────────────
st.subheader("WBS Category Progress (Level 3)")

cat_display = categories[['Activity Name','Budgeted Units','Duration % Complete',
                           'Units % Complete','Variance BL Finish Date_num','Total Float_num']].copy()
cat_display = cat_display[cat_display['Budgeted Units'] > 0]
cat_display['Duration %'] = (cat_display['Duration % Complete'] * 100).round(1)
cat_display['Units %']    = (cat_display['Units % Complete'] * 100).round(1)
cat_display['Variance (d)'] = cat_display['Variance BL Finish Date_num']
cat_display['Float (d)']    = cat_display['Total Float_num']

fig_cat = go.Figure()
fig_cat.add_trace(go.Bar(
    name='Duration % Complete',
    x=cat_display['Activity Name'], y=cat_display['Duration %'],
    marker_color='#3b82f6', text=cat_display['Duration %'].astype(str)+'%',
    textposition='outside'
))
fig_cat.add_trace(go.Bar(
    name='Units % Complete',
    x=cat_display['Activity Name'], y=cat_display['Units %'],
    marker_color='#10b981', text=cat_display['Units %'].astype(str)+'%',
    textposition='outside'
))
fig_cat.update_layout(
    barmode='group', height=350, margin=dict(t=20, b=20),
    yaxis_title='% Complete', xaxis_title=''
)
st.plotly_chart(fig_cat, use_container_width=True)

# ─── Row 3: Gantt + Delay Scatter ─────────────────────────────────
c3, c4 = st.columns([3, 2])

with c3:
    st.subheader("Top 20 Delayed Activities – Gantt View")
    delayed = df[(df['Level'] >= 5) & (df['Variance BL Finish Date_num'] < 0)].copy()
    delayed = delayed.sort_values('Variance BL Finish Date_num').head(20)
    delayed = delayed[delayed['BL Project Start'].notna() & delayed['BL Project Finish'].notna()]

    gantt_data = []
    for _, row in delayed.iterrows():
        gantt_data.append(dict(
            Task=row['Activity Name'][:40],
            Start=row['BL Project Start'], Finish=row['BL Project Finish'],
            Type='Baseline'
        ))
        if pd.notna(row['Finish']):
            gantt_data.append(dict(
                Task=row['Activity Name'][:40],
                Start=row['BL Project Start'], Finish=row['Finish'],
                Type='Actual/Forecast'
            ))

    if gantt_data:
        gdf = pd.DataFrame(gantt_data)
        fig_gantt = px.timeline(
            gdf, x_start='Start', x_end='Finish', y='Task', color='Type',
            color_discrete_map={'Baseline': '#cbd5e1', 'Actual/Forecast': '#ef4444'},
        )
        fig_gantt.update_yaxes(autorange="reversed")
        fig_gantt.update_layout(height=450, margin=dict(t=20, b=20, l=10, r=10), showlegend=True)
        st.plotly_chart(fig_gantt, use_container_width=True)

with c4:
    st.subheader("Delay vs. Progress Scatter")
    scatter_data = df[(df['Level'] >= 5) & df['Variance BL Finish Date_num'].notna() &
                      df['Units % Complete'].notna()].copy()
    fig_scatter = px.scatter(
        scatter_data,
        x='Variance BL Finish Date_num',
        y='Units % Complete',
        color='Status',
        color_discrete_map=color_map,
        hover_data=['Activity Name','Total Float_num'],
        labels={
            'Variance BL Finish Date_num': 'Schedule Variance (days)',
            'Units % Complete': 'Units % Complete'
        },
        size_max=10
    )
    fig_scatter.add_vline(x=0, line_dash='dash', line_color='gray')
    fig_scatter.update_layout(height=450, margin=dict(t=20, b=20), showlegend=False)
    st.plotly_chart(fig_scatter, use_container_width=True)

# ─── Row 4: Critical Path Table ────────────────────────────────────
st.subheader("🔴 Critical Path Activities (Negative Total Float)")
crit_table = df[(df['Level'] >= 5) & (df['Total Float_num'] < 0)].copy()
crit_table = crit_table.sort_values('Total Float_num')
crit_table['Planned Dur'] = crit_table['Planned Duration']
crit_table['Remaining Dur'] = crit_table['Remaining Duration']
crit_table['Float (d)'] = crit_table['Total Float_num']
crit_table['Var Finish (d)'] = crit_table['Variance BL Finish Date_num']
crit_table['Units %'] = (crit_table['Units % Complete'] * 100).round(1).astype(str) + '%'

display_cols = ['Activity Name','Planned Dur','Remaining Dur','Units %','Float (d)','Var Finish (d)']
st.dataframe(
    crit_table[display_cols].reset_index(drop=True),
    use_container_width=True,
    height=350,
    column_config={
        'Float (d)': st.column_config.NumberColumn(format="%d", help="Negative = critical"),
        'Var Finish (d)': st.column_config.NumberColumn(format="%d", help="Negative = delayed vs baseline"),
    }
)

# ─── Row 5: Full Filtered Table ────────────────────────────────────
st.subheader("📋 Filtered Activity Register")
show_cols = ['Activity Name','Status','Planned Duration','Remaining Duration',
             'Units % Complete','Duration % Complete','Total Float_num','Variance BL Finish Date_num']
display = filtered[show_cols].rename(columns={
    'Total Float_num':'Float (d)',
    'Variance BL Finish Date_num':'Var Finish (d)',
    'Units % Complete':'Units %',
    'Duration % Complete':'Dur %'
}).reset_index(drop=True)
display['Units %'] = (display['Units %'] * 100).round(1)
display['Dur %']   = (display['Dur %'] * 100).round(1)
st.dataframe(display, use_container_width=True, height=400)
st.caption(f"Showing {len(filtered)} of {total_acts} leaf activities after filters")
