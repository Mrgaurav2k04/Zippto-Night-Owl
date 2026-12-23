
-- =====================================================
-- ZIP P TO NIGHT OWL: 12 BUSINESS QUESTIONS
-- =====================================================


-- Q1: Total cleaned delivered orders

SELECT
    COUNT(*) AS delivered_orders
FROM orders;


-- Q2: Net GMV by city since launch

SELECT
    RANK() OVER (
        ORDER BY SUM(net_gmv) DESC
    ) AS city_rank,
    city,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM post_launch_orders
GROUP BY city
ORDER BY city_rank;


-- Q3: Night order share since launch

SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END)
        AS night_orders,
    ROUND(
        100.0 * SUM(
            CASE WHEN is_night THEN 1 ELSE 0 END
        ) / COUNT(*),
        2
    ) AS night_order_share_pct
FROM post_launch_orders;


-- Q4: Average order value by hour band

SELECT
    hour_band,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM post_launch_orders
GROUP BY hour_band
ORDER BY hour_band;


-- Q5: On-time delivery percentage

SELECT
    hour_band,
    COUNT(*) AS total_orders,
    SUM(CAST(on_time AS INTEGER))
        AS on_time_orders,
    ROUND(
        100.0 * AVG(CAST(on_time AS INTEGER)),
        2
    ) AS on_time_pct
FROM post_launch_orders
GROUP BY hour_band
ORDER BY hour_band;


-- Q6: Contribution margin per order
-- Includes all fixed night store costs.

SELECT
    hour_band,
    SUM(total_orders) AS total_orders,
    ROUND(
        SUM(contribution_margin),
        2
    ) AS total_contribution_margin,
    ROUND(
        SUM(contribution_margin)
        / SUM(total_orders),
        2
    ) AS cm_per_order
FROM city_unit_economics
GROUP BY hour_band
ORDER BY hour_band;


-- Q7: City with lowest night CM per order

SELECT
    city,
    total_orders,
    ROUND(contribution_margin, 2)
        AS contribution_margin,
    ROUND(cm_per_order, 2)
        AS cm_per_order
FROM city_unit_economics
WHERE hour_band = 'Night'
ORDER BY cm_per_order ASC
LIMIT 1;


-- Q8: Night customer repeat rate

WITH customer_night_orders AS (

    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM night_orders
    GROUP BY customer_id

)

SELECT
    COUNT(*) AS unique_night_customers,

    SUM(
        CASE
            WHEN night_order_count >= 2 THEN 1
            ELSE 0
        END
    ) AS repeat_customers,

    ROUND(
        100.0 * SUM(
            CASE
                WHEN night_order_count >= 2 THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS night_repeat_rate_pct

FROM customer_night_orders;


-- Q9: Refund rate by hour band

SELECT
    hour_band,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2)
        AS refunded_gmv,
    ROUND(
        100.0 * SUM(refund_amount) / SUM(gmv),
        2
    ) AS refund_rate_pct
FROM post_launch_orders
GROUP BY hour_band
ORDER BY hour_band;


-- Q10: Duplicate order rows removed

SELECT
    COUNT(*) AS duplicate_rows_removed
FROM removed_duplicates;


-- Q11: Raw rows stamped in UTC

SELECT
    COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE RIGHT(created_at, 1) = 'Z';


-- Q12: Night orders per assigned user
-- Includes assigned users with zero orders.

WITH customer_activity AS (

    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM night_orders
    GROUP BY customer_id

),

group_metrics AS (

    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,

        SUM(
            COALESCE(a.night_order_count, 0)
        ) AS total_night_orders,

        AVG(
            COALESCE(a.night_order_count, 0)
        ) AS night_orders_per_user

    FROM experiment_assignment e

    LEFT JOIN customer_activity a
        ON e.customer_id = a.customer_id

    GROUP BY e.experiment_group

),

comparison AS (

    SELECT
        MAX(
            CASE
                WHEN experiment_group = 'free_delivery'
                THEN night_orders_per_user
            END
        ) AS treatment_rate,

        MAX(
            CASE
                WHEN experiment_group = 'control'
                THEN night_orders_per_user
            END
        ) AS control_rate

    FROM group_metrics

)

SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    ROUND(g.night_orders_per_user, 6)
        AS night_orders_per_user,

    CASE
        WHEN g.experiment_group = 'free_delivery'
        THEN ROUND(
            100.0 * (
                c.treatment_rate - c.control_rate
            ) / NULLIF(c.control_rate, 0),
            2
        )
        ELSE 0
    END AS lift_vs_control_pct

FROM group_metrics g
CROSS JOIN comparison c
ORDER BY g.experiment_group;
