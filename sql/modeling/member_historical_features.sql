CREATE MATERIALIZED VIEW analytics.member_historical_features AS

WITH customer_history AS (
	SELECT user_id,
		MIN(created_at) AS first_purchase,
		MAX(created_at) AS last_purchase,
		COUNT(*) AS purchase_frequency,
		SUM(original_amount) AS total_gross_spend,
		AVG(original_amount) AS avg_gross_spend,
		STDDEV_SAMP(original_amount) AS std_gross_spend,
		AVG(final_amount) AS avg_net_spend,
		COUNT(voucher_id) AS promoted_transactions,
		COUNT(*) FILTER(WHERE voucher_id IS NULL)
			AS nonpromoted_transactions,
		AVG(discount_applied) FILTER (WHERE voucher_id IS NOT NULL)
			AS avg_promotion_discount,
		SUM(COALESCE(discount_applied, 0))
			AS total_discount,
		COUNT(DISTINCT(store_id)) AS unique_stores_visited
	FROM transactions
	WHERE user_id IS NOT NULL
		AND created_at >= DATE '2023-07-01'
		AND created_at < DATE '2025-01-01'
	GROUP BY user_id
)

SELECT
	user_id,
	first_purchase,
	last_purchase,

	DATE '2025-01-01' - last_purchase::DATE
		AS  recency_days,
	DATE '2025-01-01' - first_purchase::DATE
		AS observed_tenure_days,

	purchase_frequency,

	ROUND(
        purchase_frequency::NUMERIC * 30.4375
        / GREATEST(
            DATE '2025-01-01' - first_purchase::DATE,
            30.4375
        ),
        4
    ) AS monthly_purchase_frequency,

    ROUND(total_gross_spend, 2) AS total_gross_spend,
    ROUND(avg_gross_spend, 2) AS avg_gross_spend,
    ROUND(std_gross_spend, 2) AS std_gross_spend,
    ROUND(avg_net_spend, 2) AS avg_net_spend,

    promoted_transactions,
    nonpromoted_transactions,

	ROUND(
        promoted_transactions::NUMERIC
        / NULLIF(purchase_frequency, 0),
        4
    ) AS promotion_usage_rate,

    ROUND(avg_promotion_discount, 2)
        AS avg_promotion_discount,

    ROUND(total_discount, 2) AS total_discount,

    unique_stores_visited

FROM customer_history;

CREATE UNIQUE INDEX idx_member_historical_user
	ON analytics.member_historical_features (user_id);
