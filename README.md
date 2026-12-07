# Retail Customer Analytics

> A retail analytics project covering relational data modeling, SQL-based business reporting, and Bayesian modeling of promotion effects, built on more than 14.6 million simulated coffee-shop transactions.

## Overview

The project started as a retail business-intelligence analysis and grew into a deeper customer-behavior study. I wanted the analysis to answer questions that a retail or marketing team would actually care about:

- How do members and guests differ in purchasing behavior?
- Which products, categories, and discounts perform best?
- How does customer retention change across acquisition cohorts?
- Are promotions associated with customers spending more before the discount is applied?
- Are promoted transactions associated with larger baskets?
- Are there customer segments that are more or less responsive to promotions?

The workflow begins with raw monthly CSV files, cleans transaction identifiers in Python, loads the data into PostgreSQL, and builds analytical views with SQL. The Bayesian notebooks then use SQL-generated modeling data to quantify uncertainty around promotion-related differences, first across transactions overall and then across customer segments.

This is an observational analysis. Promotion assignment was not randomized, so the Bayesian results describe associations, not causal promotional lift.

## Business Recommendations

- Avoid allocating promotional budgets based solely on historical purchase frequency.
- Test promotional offers with single-purchase customers through a controlled experiment to determine whether discounts encourage additional spending or purchases.
- Evaluate historical spending and previous promotion usage as alternative ways to segment customers.
- Review discounts offered to frequent customers to determine whether they generate purchases that would not otherwise have occurred.
- Evaluate promotional performance using incremental revenue, profit margins, and repeat purchases rather than redemption rates alone.

## Power BI Dashboard

![Retail Customer Analytics dashboard](dashboard/base_view.png)

## Dataset at a glance

- **14,623,691** transactions across **17** modeling fields
- **617,551** promoted transactions (**4.22%** of all transactions)
- Loyalty membership is almost evenly split overall: **50.01% member transactions**
- Guests account for **56.82%** of promoted transactions
- Mean pre-discount transaction value is **$33.25** without a promotion and **$33.23** with a promotion
- Median pre-discount transaction value is **$31.00** in both groups
- Average basket size is approximately **4 items** in both groups

## Key Findings

The descriptive analysis showed very little separation between promoted and non-promoted transactions before discounts were applied. The Bayesian analysis reached the same conclusion after accounting for posterior uncertainty.

| Outcome | Selected model | Posterior mean difference | 94% credible interval |
|---|---|---:|---:|
| Pre-discount transaction value | Gamma regression with log link | -0.21% | [-2.03%, 1.53%] |
| Basket size | Zero- and upper-truncated Poisson | -0.27% | [-2.36%, 1.66%] |

For both outcomes, the credible interval includes zero and the posterior places essentially no probability on a difference of 5% or more. The pooled results provide little evidence of a practically meaningful change in pre-discount purchasing behavior associated with promotion use.

The notebook also showed why model checking matters:

- A Lognormal model produced a heavier upper tail than the observed transaction-value distribution.
- The Gamma likelihood provided a better posterior predictive fit for `original_amount`.
- A standard Poisson generated impossible basket sizes, so the final count model was truncated to the observed 1–9 items.
- A dispersion-flexible Generalized Poisson sensitivity model did not materially improve fit; its dispersion parameter concentrated near zero, supporting the simpler truncated Poisson.

See the full analysis in [`notebooks/customer_behavior.ipynb`](notebooks/customer_behavior.ipynb).

The part I found most useful was the model-selection process: several models produced similar treatment estimates, but their posterior predictive behavior was not equally believable. Keeping that distinction visible made the final conclusion more defensible and made the project a better representation of how I approach analytical work.

### Promotional responsiveness by purchase frequency

The pooled analysis raised another question: even if promotions are not associated with much of a change overall, are there customer segments that respond differently?

I fitted a hierarchical Gamma model to 49,569 transactions from 25,000 randomly sampled returning members, including 636 promoted transactions. Customers were grouped by their historical purchase frequency.

| Segment | Posterior probability of positive spending difference |
|---|---:|
| Single-purchase | 61.83% |
| Occasional | 46.13% |
| Frequent | 34.95% |

| Comparison | Posterior mean difference in lift | 89% credible interval | Probability of exceeding 2 percentage points |
|---|---:|---:|---:|
| Single vs. occasional | 1.27 pp | [-3.74, 7.36] | 35.18% |
| Single vs. frequent | 2.40 pp | [-2.84, 10.12] | 44.40% |
| Occasional vs. frequent | 1.12 pp | [-4.18, 7.55] | 32.70% |

Single-purchase customers showed the strongest signs of positive promotional responsiveness, particularly compared with frequent customers. However, all three credible intervals include zero, and none of the comparisons has a high probability of exceeding the provisional two-percentage-point threshold. The results do not provide enough evidence to justify targeting customers based on purchase frequency alone.

See the segment analysis in [`notebooks/experiments/hierarchical_gamma_frequency.ipynb`](notebooks/experiments/hierarchical_gamma_frequency.ipynb).

## Highlights

- Built a normalized PostgreSQL data model for customers, transactions, line items, products, stores, payment methods, and vouchers.
- Cleaned monthly transaction files in Python and bulk-loaded them into PostgreSQL using `COPY FROM STDIN`.
- Developed reusable SQL views for customer behavior, product/category performance, discount usage, and cohort retention.
- Built a transaction-level modeling dataset in SQL for promotion analysis.
- Used Bayesian regression in PyMC to test whether promoted transactions differ in pre-discount spending or basket size.
- Compared competing likelihoods with prior predictive checks, posterior diagnostics, and posterior predictive checks instead of selecting a model from fit statistics alone.
- Extended the pooled promotion analysis with a non-centered hierarchical Gamma model, using member-specific intercepts and partially pooled segment-specific promotion coefficients.
- Evaluated segment differences using posterior contrasts, practical significance thresholds, and conditional posterior predictive checks.
- Kept rejected count-model experiments in the repository to show the model-selection process rather than hiding unsuccessful approaches.

## Data and SQL Design

The PostgreSQL schema separates transaction-level and line-item data rather than flattening everything into one table.

Core tables include:

- `transactions`
- `transaction_items`
- `users`
- `menu_items`
- `stores`
- `payment_methods`
- `vouchers`

Guest purchases are represented by a nullable `user_id`, and non-promoted transactions by a nullable `voucher_id`. `transaction_items` uses an identity-generated surrogate key because a transaction can contain repeated item records.

SQL is used for both business reporting and model-ready feature construction. The repository includes views for:

- average transaction value
- customer summaries
- member vs. guest purchasing patterns
- product and category performance
- discount performance
- first purchase and monthly activity
- cohort retention
- promotion-analysis features such as basket size, distinct items, category count, transaction hour, and promotion/member indicators

### SQL example: cohort retention

One of the reusable SQL workflows calculates retention by acquisition cohort. The window function keeps each cohort's original size available while monthly active-user counts change over time:

```sql
SELECT
    TO_CHAR(cohort_month, 'FMMONTH YYYY') AS cohort_month,
    months_since_signup,
    active_users,
    FIRST_VALUE(active_users) OVER (
        PARTITION BY cohort_month
        ORDER BY months_since_signup
    ) AS cohort_size,
    ROUND(
        active_users * 100.0
        / FIRST_VALUE(active_users) OVER (
            PARTITION BY cohort_month
            ORDER BY months_since_signup
        ),
        2
    ) AS retention_rate
FROM analytics.retention_counts;
```

This sits on top of separate `first_purchase`, `user_activity`, and cohort-offset views, so the retention calculation is reproducible rather than embedded in a dashboard-only transformation.

## Bayesian Customer Behavior Analysis

For transaction $i$, promotion usage is represented by $T_i \in \lbrace 0,1 \rbrace$. The analysis estimates the promotion-group coefficient $\tau$ for two outcomes.

A small piece of the model specification shows how the business effect is connected to the likelihood. For the selected Gamma model,

$$
Y_i \sim \text{Gamma}(\mu_i,\sigma),
\qquad
\log(\mu_i)=\alpha+\tau T_i.
$$

Because the model uses a log link, $e^{\tau}$ is the promoted-to-non-promoted mean ratio, and the percent difference is

$$
100\left(e^\tau-1\right).
$$

That transformation is what turns the posterior coefficient into the business-facing effect reported in the results table.

### Pre-discount spending

Two likelihoods are evaluated:

- Lognormal
- Gamma with a log link

Priors are evaluated with prior predictive simulation before the models are fitted. Posterior predictive checks are then used to decide which likelihood better reproduces the observed transaction-value distribution.

The Gamma model is retained because it better represents the upper tail while giving the same substantive result as the Lognormal model.

### Basket size

Basket size is observed on the discrete support $\lbrace 1,\ldots,9 \rbrace$. The final model therefore uses a zero- and upper-truncated Poisson likelihood rather than allowing impossible zero-item or very large baskets.

For the truncated count model, the notebook calculates the expected basket size from the truncated distribution directly instead of treating $e^\tau$ as the observed mean ratio.

### Python example: recovering the expected basket size after truncation

The count-model coefficient lives on the underlying Poisson-rate scale, so I calculate the expected basket size from the normalized truncated probabilities before reporting the promotion effect:

```python
def truncated_poisson_mean(mu, lower=1, upper=9):
    k = np.arange(lower, upper + 1)

    logp = (
        k * np.log(mu[:, None])
        - mu[:, None]
        - gammaln(k + 1)
    )
    logp -= logp.max(axis=1, keepdims=True)

    p = np.exp(logp)
    p /= p.sum(axis=1, keepdims=True)

    return (p * k).sum(axis=1)
```

This avoids reporting the latent rate ratio as though it were automatically the observed mean basket-size ratio after truncation.

Rejected or superseded alternatives are documented in [`notebooks/experiments/`](notebooks/experiments/).

### Hierarchical promotion analysis

The pooled models estimate an overall promotion-group difference. To explore whether this difference varies across customers, I used historical purchases from July 2023 through December 2024 to define customer segments and transactions from January through June 2025 to estimate segment-level spending associations.

Purchase frequency was grouped into single-purchase (1 transaction), occasional (2–4 transactions), and frequent (5 or more transactions). Members were sampled rather than individual transactions so that all modeling-period transactions from each selected member were retained.

For transaction $i$ belonging to member $j$ in segment $g(j)$, the model is

$$
Y_{ij} \sim \text{Gamma}\left(k,\frac{k}{\mu_{ij}}\right),
\qquad
\log(\mu_{ij})=\alpha_j+\beta_{g(j)}T_{ij}.
$$

Here the Gamma distribution uses shape and rate. Member intercepts and segment promotion coefficients are partially pooled through the following non-centered parameterization:

$$
\alpha_j=a_{g(j)}+\sigma_\alpha z_j,
\qquad
\beta_g=\mu_\beta+\sigma_\beta u_g,
$$

where $z_j$ and $u_g$ have standard normal priors. The segment-level percentage difference is calculated as $100(e^{\beta_g}-1)$ for each posterior draw. Comparing corresponding draws allows uncertainty in the differences between segments to be evaluated directly.

The model produced 4,000 posterior draws across four chains with zero divergences and all R-hat statistics below 1.01.

Posterior predictive mean spending was 33.37 compared with an observed mean of 33.34, a relative error of 0.08%. All six segment-promotion group means fell within their respective 89% posterior predictive intervals, with a maximum mean error of 2.18%.

The Gamma likelihood did not reproduce the full spending distribution as well. Standard deviation was overestimated by 8.15%, and the predicted 99th and 99.9th percentiles exceeded observed values by 21.41% and 42.38%, respectively. The model is more useful for exploratory analysis of expected spending than for predicting extreme transaction amounts.

## Project Workflow

```text
Monthly retail CSV files
        |
        v
Python preprocessing
src/preprocess_transactions.py
        |
        v
PostgreSQL ingestion
src/load_postgres.ipynb
        |
        v
Relational schema + validation
sql/schema.sql
sql/eda.sql
        |
        v
Reusable KPI / customer views
sql/kpi_views/
        |
        v
Modeling view
sql/modeling/promo_analysis_dataset.sql
        |
        v
Bayesian customer behavior analysis
notebooks/customer_behavior.ipynb
        |
        v
Historical member features + modeling-period transactions
        |
        v
Customer segmentation + hierarchical Gamma modeling
src/models/customer_segments.py
src/models/hierarchical_gamma.py
        |
        v
Posterior analysis and predictive checks
notebooks/experiments/hierarchical_gamma_frequency.ipynb
```

Large source files, generated modeling datasets, and posterior NetCDF files are intentionally not included in the repository. The analysis expects local raw/processed data directories when the pipeline is run.

## Repository Structure

```text
retail_customer_analytics/
├── dashboard/
│   ├── base_view.png
│   └── filter_view.png
├── data/
│   ├── raw/
│   │   ├── transactions/
│   │   ├── transaction_items/
│   │   ├── users/
│   │   ├── menu_items/
│   │   ├── stores/
│   │   ├── vouchers/
│   │   └── payment_methods/
│   └── processed/
│       ├── transactions_clean/
│       ├── promo_analysis_dataset.csv
│       └── member_promotion_modeling.parquet
├── notebooks/
│   ├── customer_behavior.ipynb
│   └── experiments/
│       ├── README.md
│       ├── hierarchical_gamma_frequency.ipynb
│       ├── standard_poisson_basket_size.ipynb
│       └── zero_upper_truncated_generalized_poisson.ipynb
├── sql/
│   ├── schema.sql
│   ├── eda.sql
│   ├── kpi_views/
│   │   ├── cohort_retention_analysis/
│   │   └── member_vs_nonmember_summary/
│   └── modeling/
│       └── promo_analysis_dataset.sql
├── outputs/
│   └── models/
└── src/
    ├── preprocess_transactions.py
    ├── load_postgres.ipynb
    └── models/
        ├── customer_segments.py
        └── hierarchical_gamma.py
```

## Usage

The analyses are designed to be read as portfolio notebooks:

1. Review the database design in [`sql/schema.sql`](sql/schema.sql).
2. Review the exploratory and validation queries in [`sql/eda.sql`](sql/eda.sql).
3. Browse the reusable business views under [`sql/kpi_views/`](sql/kpi_views/).
4. Open [`notebooks/customer_behavior.ipynb`](notebooks/customer_behavior.ipynb) for the Bayesian promotion analysis.
5. Open [`notebooks/experiments/hierarchical_gamma_frequency.ipynb`](notebooks/experiments/hierarchical_gamma_frequency.ipynb) for the customer-segment analysis.
6. See [`notebooks/experiments/`](notebooks/experiments/) for count models that were tested and rejected.

To rebuild the local pipeline, place the source CSV files in the expected `data/raw/` directories, run the preprocessing step, create the PostgreSQL schema, load the files, and generate the modeling export used by the notebook.

## Tools

**Database and analytics:** PostgreSQL, SQL  
**Programming:** Python, pandas, NumPy  
**Bayesian modeling:** PyMC, ArviZ, ArviZ Plots, xarray  
**Visualization:** Matplotlib, Seaborn  
**Database connectivity:** psycopg2

## Limitations

- The underlying retail data are simulated, so the business findings should not be treated as estimates from a real operating company.
- Promotion assignment is observational rather than randomized; the promotion models estimate associations, not causal effects.
- The pooled Bayesian models are unadjusted promotion-group comparisons. Loyalty status differs somewhat between promoted and non-promoted transactions, although the descriptive subgroup patterns are very similar.
- The hierarchical analysis accounts for repeated member observations, but does not establish causal effects or adjust for all potential confounders.
- Only 636 transactions in the hierarchical modeling sample involved promotions, limiting the precision of segment-level comparisons.
- The hierarchical Gamma likelihood overestimates spending variability and upper-tail transaction amounts. Sensitivity to alternative likelihoods and segmentation variables remains to be evaluated.
- Large raw and processed data files and posterior samples are excluded from the repository because of their size.
- The final basket-size model captures the overall support and center of the distribution but does not reproduce every individual basket-size frequency exactly.
