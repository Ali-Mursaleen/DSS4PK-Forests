"""Simulation engine for simple forest-area dynamics and fire-driven losses.

Design notes (kept simple and transparent):
- State variable: forest_area_ha
- Annual changes per year:
  - baseline_loss_ha (background loss, e.g., logging, disease, part of historical mean)
  - fire_loss_ha = n_fires * avg_loss_per_fire_ha (+ occasional extreme events)
  - planting_gain_ha = planting_rate_ha_per_year * survival_rate
- Parameters are estimated from data and are documented in the notebook.

Functions:
- run_one: simulate one stochastic run for given years
- run_ensemble: run N stochastic runs and return aggregated results
"""

from dataclasses import dataclass
from typing import Optional, Dict, Any
import numpy as np
import pandas as pd


@dataclass
class SimulationParams:
    initial_area_ha: float
    baseline_loss_ha: float  # expected non-fire loss per year (ha)
    annual_fire_rate: float  # expected number of fires per year (lambda for Poisson)
    avg_loss_per_fire_ha: float  # expected loss per fire (ha)
    planting_rate_ha_per_year: float
    survival_rate: float
    fire_mgmt_effectiveness: float  # fraction reduction in annual_fire_rate
    extreme_fire_prob: float = 0.05
    extreme_fire_multiplier_mu: float = 3.0
    extreme_fire_multiplier_sigma: float = 1.0
    emissions_per_ha: Optional[float] = None  # Mg CO2e per ha lost


class ForestSimulator:
    def __init__(self, params: SimulationParams, random_state: Optional[int] = None):
        self.params = params
        self.rng = np.random.default_rng(random_state)

    def run_one(self, years: int):
        p = self.params
        area = p.initial_area_ha
        records = []
        for yr in range(1, years + 1):
            # Fires (Poisson)
            lam = max(0, p.annual_fire_rate * (1 - p.fire_mgmt_effectiveness))
            n_fires = self.rng.poisson(lam)

            # Fire loss
            fire_loss = n_fires * p.avg_loss_per_fire_ha

            # Extreme event
            if self.rng.random() < p.extreme_fire_prob:
                mult = self.rng.lognormal(mean=np.log(max(1e-6, p.extreme_fire_multiplier_mu)), sigma=p.extreme_fire_multiplier_sigma)
                fire_loss *= mult

            # Baseline (non-fire) loss
            baseline_loss = p.baseline_loss_ha

            # Planting
            planted_survive = p.planting_rate_ha_per_year * p.survival_rate

            # Update
            total_loss = baseline_loss + fire_loss
            area = max(0.0, area - total_loss + planted_survive)

            emissions = None
            if p.emissions_per_ha is not None:
                emissions = total_loss * p.emissions_per_ha

            records.append({
                'year': yr,
                'area_ha': area,
                'baseline_loss_ha': baseline_loss,
                'fire_loss_ha': fire_loss,
                'total_loss_ha': total_loss,
                'planted_survive_ha': planted_survive,
                'n_fires': int(n_fires),
                'emissions_Mg': emissions,
            })
        return pd.DataFrame(records)

    def run_ensemble(self, years: int, runs: int):
        dfs = []
        for i in range(runs):
            sim = ForestSimulator(self.params, random_state=self.rng.integers(0, 2 ** 31))
            df = sim.run_one(years)
            df['run'] = i
            dfs.append(df)
        return pd.concat(dfs, ignore_index=True)


def summarize_ensemble(df: pd.DataFrame) -> pd.DataFrame:
    # df has columns year, area_ha, total_loss_ha, emissions_Mg, run
    agg = df.groupby('year').agg(
        area_mean=('area_ha', 'mean'),
        area_p10=('area_ha', lambda x: np.percentile(x, 10)),
        area_p90=('area_ha', lambda x: np.percentile(x, 90)),
        loss_mean=('total_loss_ha', 'mean'),
        fires_mean=('n_fires', 'mean'),
        emissions_mean=('emissions_Mg', 'mean')
    ).reset_index()
    return agg
