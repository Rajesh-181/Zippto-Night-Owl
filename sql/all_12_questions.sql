-- Zippto Night Owl - All 12 Official Business Questions
-- Compatible with SQLite & DuckDB (ANSI SQL)
-- Database: data/zippto_clean.sqlite

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders
FROM orders_clean;

-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS rank_num,
    city,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr
FROM orders_clean
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: What share of orders since launch are night orders (%)?
SELECT
    SUM(is_night) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_order_share_pct
FROM orders_clean
WHERE since_launch = 1;

-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_inr
FROM orders_clean
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- Q5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
SELECT
    day_part,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct
FROM orders_clean
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- Q6: What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?
WITH night_cost AS (
    SELECT SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
),
agg AS (
    SELECT
        day_part,
        COUNT(*) AS orders,
        SUM(0.22 * (gmv - discount) + delivery_fee) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM orders_clean
    WHERE since_launch = 1
    GROUP BY day_part
)
SELECT
    a.day_part,
    a.orders,
    ROUND((a.net_revenue - a.rider_cost - a.packaging_cost - CASE WHEN a.day_part = 'Night' THEN n.total_night_store_cost ELSE 0 END) / a.orders, 2) AS cm_per_order_inr,
    ROUND(a.net_revenue - a.rider_cost - a.packaging_cost - CASE WHEN a.day_part = 'Night' THEN n.total_night_store_cost ELSE 0 END, 2) AS total_cm_inr,
    ROUND(CASE WHEN a.day_part = 'Night' THEN n.total_night_store_cost ELSE 0 END, 2) AS night_store_cost_inr
FROM agg a
CROSS JOIN night_cost n
ORDER BY a.day_part DESC;

-- Q7: Which city has the most negative contribution margin per night order?
WITH city_sn AS (
    SELECT city, SUM(night_store_cost) AS night_store_cost
    FROM store_nights
    GROUP BY city
),
city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - packaging_cost) AS cm_pre_store
    FROM orders_clean
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND((o.cm_pre_store - s.night_store_cost) / o.night_orders, 2) AS cm_per_night_order_inr,
    ROUND(o.cm_pre_store - s.night_store_cost, 2) AS total_night_cm_inr,
    ROUND(s.night_store_cost, 2) AS city_night_store_cost_inr
FROM city_orders o
JOIN city_sn s ON o.city = s.city
ORDER BY cm_per_night_order_inr ASC;

-- Q8: What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_clean
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
SELECT
    day_part,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv), 2) AS total_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM orders_clean
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- Q10: How many duplicate order rows did you remove?
SELECT affected_rows AS duplicate_rows_removed, original_values
FROM cleaning_log
WHERE step = 3;

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT affected_rows AS utc_raw_rows, detection_method
FROM cleaning_log
WHERE step = 1;

-- Q12: Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?
WITH user_night AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(SUM(CASE WHEN o.since_launch = 1 AND o.is_night = 1 THEN 1 ELSE 0 END), 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN orders_clean o
        ON e.customer_id = o.customer_id
    GROUP BY e.customer_id, e.experiment_group
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        1.0 * SUM(night_orders) / COUNT(*) AS night_orders_per_user
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 4) AS night_orders_per_assigned_user,
    ROUND(100.0 * (night_orders_per_user / (SELECT night_orders_per_user FROM grp WHERE experiment_group = 'control') - 1), 2) AS lift_vs_control_pct
FROM grp
ORDER BY experiment_group DESC;
