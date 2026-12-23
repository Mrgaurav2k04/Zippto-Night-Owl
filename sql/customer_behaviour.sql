WITH order_activity AS (

    SELECT
        customer_id,

        COUNT(*) FILTER (
            WHERE period = 'Pre-launch'
            AND hour_band = 'Day'
        ) AS pre_day_orders,

        COUNT(*) FILTER (
            WHERE period = 'Post-launch'
            AND hour_band = 'Day'
        ) AS post_day_orders,

        COUNT(*) FILTER (
            WHERE period = 'Post-launch'
            AND hour_band = 'Night'
        ) AS post_night_orders

    FROM orders

    GROUP BY customer_id

)

SELECT
    c.customer_id,

    c.city,

    e.experiment_group,

    COALESCE(o.pre_day_orders, 0)
        AS pre_day_orders,

    COALESCE(o.post_day_orders, 0)
        AS post_day_orders,

    COALESCE(o.post_night_orders, 0)
        AS post_night_orders,

    CASE
        WHEN COALESCE(o.post_night_orders, 0) > 0
        THEN 1
        ELSE 0
    END AS night_adopter

FROM customers c

INNER JOIN experiment_assignment e
    ON c.customer_id = e.customer_id

LEFT JOIN order_activity o
    ON c.customer_id = o.customer_id

ORDER BY c.customer_id;