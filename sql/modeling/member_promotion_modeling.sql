CREATE OR REPLACE VIEW analytics.member_promotion_modeling AS
SELECT
	t.transaction_id,
	t.user_id,
	t.created_at,
	t.original_amount,
	CASE 
		WHEN t.voucher_id IS NOT NULL THEN 1
		ELSE 0
	END AS promotion_used,

	m.purchase_frequency,
	m.avg_gross_spend,
	m.monthly_purchase_frequency,
	m.recency_days,
	m.observed_tenure_days,

	m.promotion_usage_rate,
	m.promoted_transactions,
	m.nonpromoted_transactions

FROM transactions t
INNER JOIN analytics.member_historical_features m
	ON t.user_id = m.user_id

WHERE t.created_at >= DATE '2025-01-01'
	AND t.created_at < DATE '2025-07-01'
	AND t.original_amount > 0;