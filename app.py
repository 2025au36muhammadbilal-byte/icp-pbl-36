# standalone deployment app for Streamlit
import os
import sys
import math
import uuid
import pandas as pd
from PIL import Image
from pathlib import Path
from itertools import product
import plotly.graph_objects as go
import streamlit as st

# Setup Page Configuration
st.set_page_config(
    page_title="Automotive Engineering Center",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent
uet_logo_local = BASE_DIR / 'uet_logo.png'
auto_logo_local = BASE_DIR / 'auto_logo.png'
vehicles_csv_local = BASE_DIR / 'vehicles.csv'

names = ["Xiaomi SU7 Ultra", "Xiaomi SkyNomad N90 Max"]
links = ["https://www.mi.com/global/discover/article?id=" + x for x in ("4328", "6356")]
pages = ["https://www.xiaomiev.com/ultra", "https://www.xiaomiev.com/skynomad/n90"]
reports = [
    "https://ir.mi.com/system/files-encrypted/nasdaq_kms/assets/2025/03/18/6-16-00/Xiaomi%20Corp_24Q4_ER_ENG%20vF.pdf#page=28",
    "https://ir.mi.com/static-files/c5e93e1b-97ce-4412-947b-6a8b988ce8b1#page=6"
]
uet = "https://aec.uet.edu.pk/"

def title(i):
    return f"[{names[i]}]({links[i]})"

# Page Header
col1, col2, col3 = st.columns([1, 8, 1])
with col1:
    if uet_logo_local.exists():
        st.image(str(uet_logo_local), width=85)
with col2:
    st.title("Automotive Engineering Center")
    st.subheader("University of Engineering and Technology, Lahore")
with col3:
    if auto_logo_local.exists():
        st.image(str(auto_logo_local), width=85)

st.markdown(f"**[UET Lahore]({uet})**　 ·　 **Muhammad Bilal　 /　 2025-AU-36**")
st.write("--- ")

# Sidebar Inputs for Journey
st.sidebar.header("Journey Configuration")
vehicle = st.sidebar.selectbox("Active Vehicle", names, index=0)
k = names.index(vehicle)

mode = st.sidebar.radio("Driving Preset Mode", ["Eco", "Normal", "Sport", "Custom"], index=1)
modes = {"Eco": 60, "Normal": 80, "Sport": 100}
custom_v = st.sidebar.slider("Custom Speed (km/h)", 40, 130, 90)
V = modes.get(mode, custom_v)

D = st.sidebar.number_input("Journey Distance (km)", value=240.0)
L = st.sidebar.number_input("Payload weight (kg)", value=140.0)
T = st.sidebar.number_input("Maximum Travel Time (h)", value=3.25)
limit = st.sidebar.slider("Permitted speed limit (km/h)", 40, 130, 110)

S = st.sidebar.slider("Starting State of Charge (%)", 0, 100, 90)
R = st.sidebar.slider("Minimum Reserve SOC (%)", 0, 100, 15)
W = st.sidebar.slider("Wind magnitude (m/s) (neg=headwind)", -30, 30, 0)
heated = st.sidebar.checkbox("Cabin Heating Active (1000W)", value=False)

with st.sidebar.expander("Environment & Testing Settings"):
    grade = st.slider("Road gradient (%)", -15.0, 15.0, 0.0, step=0.1)
    rho = st.number_input("Air Density (kg/m³)", value=1.2)
    eff = st.slider("Drivetrain Efficiency (%)", 1.0, 100.0, 95.0, step=0.5)
    brake = st.number_input("Assumed Braking Deceleration (m/s²)", value=6.0)
    unit = st.number_input("Weight per passenger (kg)", value=70.0)
    head = st.number_input("Scenario Headwind (m/s)", value=5.0)
    alt = st.slider("Alternate Initial SOC (%)", 0, 100, 65)

# Main Dashboard Tabs
tab1, tab2, tab3 = st.tabs(["Journey Simulation & Performance", "Technical Specifications", "Interactive Graphs"])

na = "Not officially disclosed."
specs = [
    ("Type", "Production battery electric sedan", "Production 7-seat extended-range SUV"),
    ("Drive", "Three motors • AWD", "Two motors • AWD + 1.5T extender"),
    ("Peak output", "1,548 PS [A]", "310 kW"),
    ("Motor detail", "V8s • 425 kW per V8s motor", na),
    ("Peak torque", na, na),
    ("Top speed", ">359 km/h [A]", "190 km/h"),
    ("0–100 km/h", "1.98 s [A] • excludes rollout, P Zero Trofeo RS", "5.9 s • protocol may differ"),
    ("Battery", na, "76 kWh • ternary lithium"),
    ("Usable energy", na, na),
    ("EV range • CLTC", na, "464 km [B]"),
    ("Combined • CLTC", "Battery only", "1,705 km [B] • includes fuel"),
    ("Charging", na, "Up to 285 km CLTC added in 15 min"),
    ("Consumption • electric", na, na),
    ("L × W × H (mm)", na, "5,285 × 1,998 × 1,825"),
    ("Wheelbase", na, "3,080 mm"),
    ("Curb mass", na, na),
    ("Drag coefficient", na, na),
    ("Frontal area", na, na),
    ("Aerodynamics", "Up to 285 kg downforce at 350 km/h", na),
    ("Brakes", "Carbon ceramic • 6 front / 4 rear pistons", "100–0 km/h in 38.57 m"),
    ("Tyres", "Trofeo RS for acceleration test", "255 mm front • 265 mm rear"),
    ("Suspension", "Dual-chamber air", "Double wishbone front • multi-link rear • air"),
    ("Energy system", "1,330 kW peak battery discharge", "60 L tank • 6.6 kW external output")
]
peak = [1548 * 735.49875 / 1000, 310]
g_const = 9.81
colors = ["#0066CC", "#E87522"]
labels = [
    "Curb mass (kg)",
    "Drag coefficient Cd",
    "Frontal area (m²)",
    "Rolling coefficient",
    "Usable energy (kWh)",
    "Wheel radius (m)",
    "Available wheel force (N)",
    "Motor torque (N·m)"
]
bounds = [(100, 10000), (0, 2), (0, 15), (0, 0.2), (0, 500), (0, 2), (0, 100000), (0, 50000)]

def valid(x, lo, hi):
    return isinstance(x, (float, int)) and math.isfinite(x) and lo < x <= hi

def simulate(i, p, V_speed, D_dist, L_load, W_wind, S_soc, R_res, T_time, speed_limit, road_grade, air_density, η, aux, deceleration):
    mass, cd, A, fr, C, radius, F, tau = p
    v = V_speed / 3.6
    t = D_dist / V_speed
    a = math.atan(road_grade / 100)
    m = mass + L_load if mass else None
    y = {"Speed (m/s)": v, "Time (h)": t, "Braking (m)": v * v / (2 * deceleration), "Auxiliary (W)": aux}
    if m:
        y["Mass (kg)"] = m
        y["Grade force (N)"] = m * g_const * math.sin(a)
        y["Peak (kW/t)"] = peak[i] * 1000 / m
        if tau:
            y["Torque (N·m/t)"] = tau * 1000 / m
        if fr:
            y["Rolling (N)"] = fr * m * g_const * math.cos(a)
    if cd and A:
        y["Drag (N)"] = 0.5 * air_density * cd * A * (v - W_wind) * abs(v - W_wind)
    fail = []
    if V_speed > speed_limit:
        fail.append("speed limit")
    if t > T_time + 1e-9:
        fail.append("time limit")
    missing = [labels[j] for j in range(5) if not p[j]]
    if not missing or missing == [labels[4]]:
        road = y["Rolling (N)"] + y["Drag (N)"] + y["Grade force (N)"]
        wheel = max(0, road) * v
        P = wheel / η + aux
        E = P * t / 1000
        rate = 100 * E / D_dist
        y.update({
            "Road load (N)": road,
            "Traction (N)": max(0, road),
            "Wheel power (kW)": wheel / 1000,
            "Battery (kW)": P / 1000,
            "Trip (kWh)": E,
            "kWh/100 km": rate,
            "Loss (W)": wheel * (1 / η - 1),
            "Net efficiency (%)": 100 * wheel / P
        })
        if radius:
            y["Wheel torque (N·m)"] = max(0, road) * radius
        if F:
            y["Acceleration (m/s²)"] = (F - road) / m
            q = (F - y["Drag (N)"]) / (m * g_const * math.hypot(1, fr))
            if 0 <= q < 1:
                u = math.asin(q) - math.atan(fr)
                if u >= 0:
                    y["Climb limit (%)"] = 100 * math.tan(u)
            if road > F:
                fail.append("wheel force")
        if wheel > peak[i] * 1000:
            fail.append("peak power")
        if C:
            available = C * S_soc / 100
            y.update({
                "Available (kWh)": available,
                "Range (km)": C * S_soc / rate,
                "Reserve range (km)": C * max(0, S_soc - R_res) / rate,
                "Demand (% pack)": 100 * E / C,
                "Shortfall (kWh)": max(0, E - available)
            })
            if E > available + 1e-9:
                fail.append("depleted before arrival")
            else:
                y["Arrival (%)"] = max(0, S_soc - 100 * E / C)
                if y["Arrival (%)"] + 1e-9 < R_res:
                    fail.append("reserve")
    y["Status"] = "Not feasible • " + ", ".join(fail) if fail else ("Incomplete" if missing else "Feasible")
    return y

def fmt(x):
    return f"{x:,.2f}" if isinstance(x, (int, float)) else str(x) if x is not None else "—"

# Provide reasonable default evaluation values for formulas when inputs are incomplete
default_parameters = [
    [2200, 0.195, 2.2, 0.011, 101.0, 0.35, 8000, 1200], # SU7 Ultra Defaults
    [2500, 0.24, 2.6, 0.012, 76.0, 0.38, 7000, 1000]    # N90 Max Defaults
]

active_vals = default_parameters[k]
curr_sim = simulate(k, active_vals, V, D, L, T, S, R, W, limit, grade, rho, eff/100, 1000 if heated else 210, brake)

with tab1:
    st.markdown(f"### Active Vehicle Analysis: {names[k]}")
    st.markdown(f"**Status:** {curr_sim['Status']}")
    
    # Render Metric Cards
    m_col1, m_col2, m_col3, m_col4 = st.columns(4)
    m_col1.metric("Travel Time", f"{fmt(curr_sim['Time (h)'])} h")
    m_col2.metric("Aerodynamic Drag", f"{fmt(curr_sim.get('Drag (N)', '—'))} N")
    m_col3.metric("Road Load", f"{fmt(curr_sim.get('Road load (N)', '—'))} N")
    m_col4.metric("Trip Consumption", f"{fmt(curr_sim.get('Trip (kWh)', '—'))} kWh")

    st.markdown("#### Scenario Comparison Explorer (72 Combinations)")
    st.write("Simulating travel behavior under combinations of speed, headwind, starting charge, payload weights, and vehicle configurations.")
    
    records = []
    for i_v, pr_mode, w_wind, count, start_s in product(range(2), ["Eco", "Normal", "Sport"], [0, -head], [2, 3, 4], [S, alt]):
        spd = modes[pr_mode]
        res = simulate(i_v, default_parameters[i_v], spd, D, count * unit, w_wind, start_s, R, T, limit, grade, rho, eff/100, 1000 if heated else 210, brake)
        records.append({
            "Vehicle": names[i_v],
            "Preset Mode": pr_mode,
            "Speed (km/h)": spd,
            "Wind Speed (m/s)": w_wind,
            "Passenger Count": count,
            "Trip Status": res["Status"],
            "Trip Energy (kWh)": res.get("Trip (kWh)", 0.0),
            "Arrival Charge (%)": res.get("Arrival (%)", 0.0)
        })
    df_scenarios = pd.DataFrame(records)
    st.dataframe(df_scenarios, use_container_width=True)

    # Downloader widget
    csv_bytes = df_scenarios.to_csv(index=False).encode('utf-8-sig')
    st.download_button(
        label="Download Scenario Run Matrices (CSV)",
        data=csv_bytes,
        file_name="Motorway_Energy_Scenarios.csv",
        mime="text/csv"
    )

with tab2:
    st.markdown("### Manufacturer Specifications Compare")
    st.write("The design constraints and physical properties evaluated directly within the engineering mechanics formula matrices:")
    tbl_data = []
    for row in specs:
        tbl_data.append({"Parameter": row[0], "Xiaomi SU7 Ultra": row[1], "Xiaomi SkyNomad N90 Max": row[2]})
    st.table(pd.DataFrame(tbl_data))

with tab3:
    st.markdown("### Interactive Performance Modeling Chart")
    speed_range = list(range(40, 140, 5))
    
    fig = go.Figure()
    for i in range(2):
        y_power = []
        for s_v in speed_range:
            eval_sim = simulate(i, default_parameters[i], s_v, D, L, T, S, R, W, limit, grade, rho, eff/100, 1000 if heated else 210, brake)
            y_power.append(eval_sim.get("Battery (kW)", 0.0))
            
        fig.add_scatter(
            x=speed_range,
            y=y_power,
            name=names[i],
            mode="lines+markers",
            line=dict(color=colors[i], width=3)
        )
    
    fig.update_layout(
        title="Battery Discharge Power Requirement vs Cruising Speed",
        xaxis_title="Cruising Speed (km/h)",
        yaxis_title="Calculated Battery Output (kW)",
        template="plotly_white"
    )
    st.plotly_chart(fig, use_container_width=True)
