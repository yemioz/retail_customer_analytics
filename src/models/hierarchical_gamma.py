from pathlib import Path

import arviz as az
import matplotlib.pyplot as plt
import netCDF4
import numpy as np
import pandas as pd
import pymc as pm
from customer_segments import (
    build_segments,
    load_data,
    sample_members,
)

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs/models"

def prepare_model_data(df: pd.DataFrame, segment_col: str="frequency_segment") -> dict:
    y = df["original_amount"].to_numpy()
    promotion_used = df["promotion_used"].to_numpy()

    member_idx, member_labels = pd.factorize(df["user_id"])
    segment_idx, segment_labels = pd.factorize(df[segment_col])

    coords = {
        "member": member_labels,
        "segment": segment_labels,
        "observation": np.arange(len(y))
    }

    member_segment_idx = (
        pd.DataFrame({"member_idx": member_idx, "segment_idx": segment_idx}
        ).drop_duplicates(subset="member_idx")
        .sort_values("member_idx")["segment_idx"]
        .to_numpy()
    )

    return {
        "y": y,
        "promotion_used": promotion_used,
        "member_idx": member_idx,
        "segment_idx": segment_idx,
        "member_segment_idx": member_segment_idx,
        "coords": coords,
    }

def build_model(model_data: dict) -> pm.Model:
    with pm.Model(coords=model_data["coords"]) as model:
        promotion_used = pm.Data(
            "promotion_used",
            model_data["promotion_used"],
            dims="observation"
        )

        member_idx = pm.Data(
            "member_idx",
            model_data["member_idx"],
            dims="observation"
        )

        segment_idx = pm.Data(
            "segment_idx",
            model_data["segment_idx"],
            dims="observation"
        )

        member_segment_idx = pm.Data(
            "member_segment_idx",
            model_data["member_segment_idx"],
            dims="member"
        )

        # segment baseline spending
        a = pm.Normal("a", mu=np.log(33), sigma=0.25, dims="segment")

        # member-level baseline spending variation
        sigma_alpha = pm.HalfNormal("sigma_alpha", sigma=0.2)

        z_alpha = pm.Normal("z_alpha", mu=0, sigma=1, dims="member")

        alpha = pm.Deterministic("alpha", a[member_segment_idx] + sigma_alpha * z_alpha)

        # promotional responsiveness hyperpriors
        mu_beta = pm.Normal("mu_beta", mu=0, sigma=0.1)

        sigma_beta = pm.HalfNormal("sigma_beta", sigma=0.1)

        # segment-specific promotional responsiveness
        z_beta = pm.Normal("z_beta", mu=0, sigma=1, dims="segment")

        beta = pm.Deterministic("beta", mu_beta + sigma_beta * z_beta, dims="segment")

        # expected transaciton value
        mu = pm.math.exp(alpha[member_idx] + beta[segment_idx] * promotion_used)

        # gamma shape parameter
        k = pm.LogNormal("k", mu=np.log(5), sigma=0.5)

        # likelihood
        pm.Gamma(
            "original_amount",
            alpha=k,
            beta=k/mu,
            observed=model_data["y"],
            dims="observation"
        )

        pm.Deterministic("promotion_lift", 100 * (pm.math.exp(beta) - 1), dims="segment")

    return model

def prior_predictive_check(model: pm.Model, model_data: dict, draws: int = 500):
    with model:
        prior = pm.sample_prior_predictive(draws=draws, random_seed=42)

    predicted = prior.prior_predictive["original_amount"].values

    quantiles = [0.01, 0.5, 0.95, 0.99, 0.999]

    print("Prior predictive:", np.quantile(predicted, quantiles))
    print("Observed:", np.quantile(model_data["y"], quantiles))

    print("Proportion above 150:", np.mean(predicted > 150))

    az.plot_ppc_dist(
        prior,
        group="prior_predictive",
        var_names=["original_amount"],
        num_samples=50,
        backend="matplotlib",
        visuals={"observed_dist": True}
    )
    plt.xlim(0, 150)
    plt.show()

    print(az.summary(prior, var_names=["promotion_lift"], group="prior", kind="stats"))

    return prior

def fit_model(model: pm.Model):
    with model:
        trace = pm.sample(draws=1000,
            tune=2000,
            chains=4,
            cores=4,
            target_acept=0.99,
            random_seed=42
        )

    return trace


if __name__ == "__main__":
    df = build_segments(load_data())
    sample_df = sample_members(df, 25_000)

    model_data = prepare_model_data(sample_df)
    model = build_model(model_data)

    # prior = prior_predictive_check(model, model_data)

    trace = fit_model(model)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    trace.to_netcdf("outputs/models/hierarchical_gamma_25k.nc", engine="netcdf4")
