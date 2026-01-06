"""Run simulation scenarios and save outputs to data/"""
import pandas as pd
import numpy as np
from pathlib import Path
from modules.simulation import SimulationParams, ForestSimulator

# load data
loss = pd.read_csv('data/cleaned_tree_cover_loss_annual.csv')
fires = pd.read_csv('data/cleaned_fire_alerts_weekly.csv')

pak_loss = loss[loss['iso']=='PAK'].sort_values('year')
annual_fires = fires[fires['iso']=='PAK'].groupby(fires['year'].astype(int))['fire_count'].sum().reset_index()

median_loss = pak_loss['tree_loss_ha'].median()
recent_loss_mean = pak_loss[pak_loss['year']>=2018]['tree_loss_ha'].mean()
annual_fires_mean = annual_fires['fire_count'].mean()

# estimate emissions per ha from recent data
recent = pak_loss[pak_loss['year']>=2018]
if recent['tree_loss_ha'].sum() > 0:
    emissions_per_ha = recent['emissions_Mg'].sum() / recent['tree_loss_ha'].sum()
else:
    emissions_per_ha = None

# Defaults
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

# Scenario definitions
years = 5
nruns = 500
scenarios = {}

# Baseline
scenarios['Baseline'] = SimulationParams(
    initial_area_ha=defaults['initial_area_ha'],
    baseline_loss_ha=defaults['baseline_loss_ha'],
    annual_fire_rate=defaults['annual_fire_rate'],
    avg_loss_per_fire_ha=defaults['avg_loss_per_fire_ha'],
    planting_rate_ha_per_year=defaults['planting_med_ha_per_year'],
    survival_rate=defaults['survival_rate_native'],
    fire_mgmt_effectiveness=defaults['fire_mgmt_medium'],
    extreme_fire_prob=defaults['extreme_fire_prob'],
    extreme_fire_multiplier_mu=defaults['extreme_fire_multiplier_mu'],
    extreme_fire_multiplier_sigma=defaults['extreme_fire_multiplier_sigma'],
    emissions_per_ha=defaults['emissions_per_ha']
)
scenarios['No planting'] = SimulationParams(**{**scenarios['Baseline'].__dict__, 'planting_rate_ha_per_year': 0})
scenarios['No fire management'] = SimulationParams(**{**scenarios['Baseline'].__dict__, 'fire_mgmt_effectiveness': defaults['fire_mgmt_none']})
scenarios['Low planting'] = SimulationParams(**{**scenarios['Baseline'].__dict__, 'planting_rate_ha_per_year': defaults['planting_low_ha_per_year']})
scenarios['High planting'] = SimulationParams(**{**scenarios['Baseline'].__dict__, 'planting_rate_ha_per_year': defaults['planting_high_ha_per_year']})
scenarios['Non-native planting'] = SimulationParams(**{**scenarios['Baseline'].__dict__, 'survival_rate': defaults['survival_rate_non_native']})
scenarios['Manmade planting'] = SimulationParams(**{**scenarios['Baseline'].__dict__, 'survival_rate': defaults['survival_rate_manmade']})

# Run simulations
Path('data').mkdir(parents=True, exist_ok=True)
all_results = []
summary_rows = []
for name, params in scenarios.items():
    sim = ForestSimulator(params)
    df = sim.run_ensemble(years, nruns)
    df['scenario'] = name
    all_results.append(df)

    agg = df.groupby('year').agg(area_mean=('area_ha','mean'), area_p10=('area_ha', lambda x: np.percentile(x,10)), area_p90=('area_ha', lambda x: np.percentile(x,90)), loss_mean=('total_loss_ha','mean'), fires_mean=('n_fires','mean'), emissions_mean=('emissions_Mg','mean')).reset_index()
    agg['scenario'] = name
    summary_rows.append(agg)

all_results = pd.concat(all_results, ignore_index=True)
summary_df = pd.concat(summary_rows, ignore_index=True)

all_results.to_csv('data/simulation_runs_raw.csv', index=False)
summary_df.to_csv('data/simulation_results_summary.csv', index=False)

final = summary_df[summary_df['year']==years][['scenario','area_mean','area_p10','area_p90','loss_mean','fires_mean','emissions_mean']]
final.to_csv('data/simulation_results.csv', index=False)

print('Done. Wrote simulation outputs to data/')
print(final.sort_values('area_mean', ascending=False))
