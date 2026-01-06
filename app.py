"""Streamlit app for the Forest DSS simulation

Features:
- Sidebar controls to choose horizon, Monte Carlo runs, planting rate, unit (ha or trees/year), species, location, and fire management
- Save scenarios to compare multiple parameter sets
- Run simulations using modules/simulation.ForestSimulator
- Download results as CSV
"""

import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from modules.simulation import SimulationParams, ForestSimulator, summarize_ensemble

st.set_page_config(page_title='Forest DSS Simulator', layout='wide')

# Load species catalog (kept in-session; initial values from CSV)
SPECIES_FILE = 'data/species_catalog.csv'
species_df = pd.read_csv(SPECIES_FILE)
if 'species_catalog' not in st.session_state:
    st.session_state['species_catalog'] = species_df.to_dict('records')

# Sidebar controls
st.sidebar.header('Simulation Controls')
years = st.sidebar.slider('Projection horizon (years)', 1, 10, 5)
runs = st.sidebar.slider('Monte Carlo runs', 50, 2000, 500, step=50)

planting_unit = st.sidebar.selectbox('Planting units', ['hectares/year', 'trees/year'])
trees_per_ha = st.sidebar.number_input('Trees per hectare (if using trees)', value=400, step=10)

preset = st.sidebar.selectbox('Planting preset', ['Low', 'Medium', 'High', 'Custom'])

# Species editor (in-app only)
with st.sidebar.expander('Species editor (in-app; changes not auto-exported)', expanded=False):
    new_name = st.text_input('New species name')
    new_type = st.selectbox('Type', ['native', 'non-native', 'manmade'], index=0)
    new_surv = st.number_input('Survival rate (0-1)', min_value=0.0, max_value=1.0, value=0.6, step=0.01)
    new_notes = st.text_input('Notes')
    if st.button('Add species'):
        st.session_state['species_catalog'].append({'species': new_name or f'Custom-{len(st.session_state["species_catalog"]) + 1}', 'type': new_type, 'survival_rate': new_surv, 'notes': new_notes})
        st.success('Species added to session catalog')
    st.markdown('**Current session species**')
    for i, s in enumerate(st.session_state['species_catalog']):
        cols = st.columns([3,1])
        cols[0].markdown(f"**{s['species']}** — {s.get('notes','')}")
        if cols[1].button(f'Remove {i}'):
            st.session_state['species_catalog'].pop(i)
            st.experimental_rerun()

# Species list for selection uses session catalog
species_list = [s['species'] for s in st.session_state['species_catalog']]

# Retrieve defaults from the dataset (reuse logic from notebook)
@st.cache_data
def compute_defaults():
    loss = pd.read_csv('data/cleaned_tree_cover_loss_annual.csv')
    fires = pd.read_csv('data/cleaned_fire_alerts_weekly.csv')
    pak_loss = loss[loss['iso']=='PAK'].sort_values('year')
    median_loss = pak_loss['tree_loss_ha'].median()
    recent_loss_mean = pak_loss[pak_loss['year']>=2018]['tree_loss_ha'].mean()
    annual_fires = fires[fires['iso']=='PAK'].groupby(fires['year'].astype(int))['fire_count'].sum().reset_index()
    annual_fires_mean = annual_fires['fire_count'].mean()
    recent = pak_loss[pak_loss['year']>=2018]
    if recent['tree_loss_ha'].sum() > 0:
        emissions_per_ha = recent['emissions_Mg'].sum() / recent['tree_loss_ha'].sum()
    else:
        emissions_per_ha = None
    defaults = {
        'initial_area_ha': max(1000, int(median_loss * 100)),
        'baseline_loss_ha': recent_loss_mean * 0.7 if not np.isnan(recent_loss_mean) else median_loss * 0.7,
        'annual_fire_rate': annual_fires_mean,
        'avg_loss_per_fire_ha': (recent_loss_mean / annual_fires_mean) if annual_fires_mean>0 else (median_loss * 0.05),
        'planting_low_ha_per_year': max(0, int(0.5 * median_loss)),
        'planting_med_ha_per_year': max(1, int(1.0 * median_loss)),
        'planting_high_ha_per_year': max(5, int(3.0 * median_loss)),
        'survival_rate_native': 0.7,
        'survival_rate_non_native': 0.5,
        'survival_rate_manmade': 0.45,
        'fire_mgmt_none': 0.0,
        'fire_mgmt_medium': 0.3,
        'fire_mgmt_high': 0.6,
        'extreme_fire_prob': 0.05,
        'extreme_fire_multiplier_mu': 3.0,
        'extreme_fire_multiplier_sigma': 1.0,
        'emissions_per_ha': emissions_per_ha
    }
    return defaults

defaults = compute_defaults()

# Planting rate chooser
if preset != 'Custom':
    if preset == 'Low':
        planting_ha = defaults['planting_low_ha_per_year']
    elif preset == 'Medium':
        planting_ha = defaults['planting_med_ha_per_year']
    else:
        planting_ha = defaults['planting_high_ha_per_year']
else:
    planting_ha = st.sidebar.number_input('Custom planting (ha/year)', value=int(defaults['planting_med_ha_per_year']), step=10)

if planting_unit == 'trees/year':
    planting_ha = planting_ha / max(1, trees_per_ha)

# Species chooser
species_list = species_df['species'].tolist()
selected_species = st.sidebar.selectbox('Tree species / type', species_list)
spec_row = species_df[species_df['species']==selected_species].iloc[0]
survival_rate = float(spec_row['survival_rate'])

# Location effect
location = st.sidebar.selectbox('Planting location', ['Natural', 'Manmade'])
if location == 'Manmade':
    survival_rate = min(survival_rate, defaults['survival_rate_manmade'])

# Fire management
fire_mgmt = st.sidebar.slider('Fire management effectiveness', 0.0, 1.0, float(defaults['fire_mgmt_medium']), step=0.05)

# Initial area override
initial_area = st.sidebar.number_input('Initial forest area (ha)', value=defaults['initial_area_ha'], step=100)

st.sidebar.markdown('---')
scenario_name = st.sidebar.text_input('Scenario name', value='My scenario')
if 'scenarios' not in st.session_state:
    st.session_state['scenarios'] = {}

if st.sidebar.button('Save scenario'):
    st.session_state['scenarios'][scenario_name] = {
        'years': years,
        'runs': runs,
        'planting_ha': planting_ha,
        'survival_rate': survival_rate,
        'fire_mgmt': fire_mgmt,
        'initial_area': initial_area,
        'species': selected_species,
        'location': location,
    }
    st.sidebar.success(f'Saved scenario: {scenario_name}')

st.sidebar.markdown('Saved scenarios:')
for name in list(st.session_state['scenarios'].keys()):
    if st.sidebar.button(f'Run {name}'):
        params = st.session_state['scenarios'][name]
        sim_params = SimulationParams(
            initial_area_ha=params['initial_area'],
            baseline_loss_ha=defaults['baseline_loss_ha'],
            annual_fire_rate=defaults['annual_fire_rate'],
            avg_loss_per_fire_ha=defaults['avg_loss_per_fire_ha'],
            planting_rate_ha_per_year=params['planting_ha'],
            survival_rate=params['survival_rate'],
            fire_mgmt_effectiveness=params['fire_mgmt'],
            extreme_fire_prob=defaults['extreme_fire_prob'],
            extreme_fire_multiplier_mu=defaults['extreme_fire_multiplier_mu'],
            extreme_fire_multiplier_sigma=defaults['extreme_fire_multiplier_sigma'],
            emissions_per_ha=defaults['emissions_per_ha']
        )
        with st.spinner('Running simulation...'):
            sim = ForestSimulator(sim_params)
            df = sim.run_ensemble(params['years'], params['runs'])
            # Keep results in session only (no auto-export); user may download explicitly
            if 'last_run_results' not in st.session_state:
                st.session_state['last_run_results'] = {}
            st.session_state['last_run_results'][name] = df
            st.success(f'Completed: {name}. Results are available in the app (no file written).')
            if st.sidebar.checkbox(f'Export {name} to CSV (explicit action)', value=False, key=f'export_{name}'):
                csv_path = f'data/simulation_run_{name}.csv'
                df.to_csv(csv_path, index=False)
                st.sidebar.success(f'Exported {name} to {csv_path}')

if st.button('Run current inputs'):
    sim_params = SimulationParams(
        initial_area_ha=initial_area,
        baseline_loss_ha=defaults['baseline_loss_ha'],
        annual_fire_rate=defaults['annual_fire_rate'],
        avg_loss_per_fire_ha=defaults['avg_loss_per_fire_ha'],
        planting_rate_ha_per_year=planting_ha,
        survival_rate=survival_rate,
        fire_mgmt_effectiveness=fire_mgmt,
        extreme_fire_prob=defaults['extreme_fire_prob'],
        extreme_fire_multiplier_mu=defaults['extreme_fire_multiplier_mu'],
        extreme_fire_multiplier_sigma=defaults['extreme_fire_multiplier_sigma'],
        emissions_per_ha=defaults['emissions_per_ha']
    )
    with st.spinner('Running simulation...'):
        sim = ForestSimulator(sim_params)
        df = sim.run_ensemble(years, runs)

    # Show summary
    summary = summarize_ensemble(df)
    st.subheader('Projection summary (mean and 10/90 percentiles)')
    st.dataframe(summary.style.format({'area_mean':'{:.0f}','area_p10':'{:.0f}','area_p90':'{:.0f}'}))

    # Plot
    fig, ax = plt.subplots(figsize=(8,4))
    ax.plot(summary['year'], summary['area_mean'], label='Mean area')
    ax.fill_between(summary['year'], summary['area_p10'], summary['area_p90'], alpha=0.2, label='10-90%')
    ax.set_xlabel('Year')
    ax.set_ylabel('Forest area (ha)')
    ax.set_title(f'Simulation: {scenario_name}')
    ax.legend()
    st.pyplot(fig)

    # Map animation: show planted and loss dots over years (pydeck)
    show_map = st.checkbox('Show map animation (planting & loss events)', value=False)
    if show_map:
        import pydeck as pdk
        import time
        # Pakistan approximate bounding box
        lat_min, lat_max = 23.5, 37.1
        lon_min, lon_max = 60.8, 77.8

        ha_per_dot = st.slider('Hectares per dot (smaller = more dots)', 1, 100, 10)
        dot_scale = st.slider('Dot visual scale', 5, 200, 50)

        # Build synthetic spatial events based on mean planting & loss per year
        rng = np.random.default_rng(seed=42)
        points = []
        for _, row in summary.iterrows():
            y = int(row['year'])
            # Planting (use planting_rate * survival_rate)
            planting_gain_ha = planting_ha * survival_rate
            n_plants = int(round(planting_gain_ha / ha_per_dot))
            for i in range(max(0, n_plants)):
                lat = rng.uniform(lat_min, lat_max)
                lon = rng.uniform(lon_min, lon_max)
                points.append({'year': y, 'lat': lat, 'lon': lon, 'color': [34,139,34], 'radius': ha_per_dot * dot_scale, 'type': 'plant'})

            # Loss events (use mean loss for that year)
            loss_ha = row.get('loss_mean', 0.0)
            n_loss = int(round(loss_ha / ha_per_dot))
            for i in range(max(0, n_loss)):
                lat = rng.uniform(lat_min, lat_max)
                lon = rng.uniform(lon_min, lon_max)
                points.append({'year': y, 'lat': lat, 'lon': lon, 'color': [220,20,60], 'radius': ha_per_dot * dot_scale, 'type': 'loss'})

        points_df = pd.DataFrame(points)

        if points_df.empty:
            st.info('No spatial points generated with current settings (increase planting or reduce ha per dot).')
        else:
            year_slider = st.slider('Map year (show cumulative up to)', 1, years, 1)
            # Autoplay
            play = st.button('Play animation')
            map_container = st.empty()

            tooltip = {
                'html': '<b>Year:</b> {year} <br/><b>Type:</b> {type}',
                'style': {'backgroundColor': 'steelblue', 'color': 'white'}
            }

            def render_for_year(y):
                subset = points_df[points_df['year'] <= y]
                layer = pdk.Layer(
                    'ScatterplotLayer',
                    data=subset,
                    get_position='[lon, lat]',
                    get_fill_color='color',
                    get_radius='radius',
                    radius_scale=1,
                    pickable=True,
                    auto_highlight=True
                )
                view = pdk.ViewState(latitude=30.3753, longitude=69.3451, zoom=5, pitch=0)
                deck = pdk.Deck(layers=[layer], initial_view_state=view, tooltip=tooltip)
                map_container.pydeck_chart(deck)

            if play:
                for y in range(1, years + 1):
                    render_for_year(y)
                    time.sleep(0.8)
            else:
                render_for_year(year_slider)

    # Download
    csv = df.to_csv(index=False)
    st.download_button('Download raw runs CSV', data=csv, file_name=f'simulation_runs_{scenario_name}.csv', mime='text/csv')

    # Simple KPIs
    final_row = summary[summary['year']==years].iloc[0]
    col1, col2, col3 = st.columns(3)
    col1.metric('Mean final area (ha)', f"{final_row['area_mean']:.0f}")
    col2.metric('10% quantile (ha)', f"{final_row['area_p10']:.0f}")
    col3.metric('90% quantile (ha)', f"{final_row['area_p90']:.0f}")

    if defaults['emissions_per_ha'] is not None:
        avoided = (defaults['emissions_per_ha'] * (defaults['initial_area_ha'] - final_row['area_mean']))
        st.write(f"Estimated net emissions (Mg) over last year: ~{final_row['area_mean'] * defaults['emissions_per_ha']:.0f}")

st.write('---')
st.write('Tips: Use the sidebar to save scenarios, then run saved scenarios to compare parameter choices. Planting units can be switched to trees/year (uses Trees per ha conversion).')