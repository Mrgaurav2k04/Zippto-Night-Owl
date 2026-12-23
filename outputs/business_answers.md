# Zippto Night Owl
## Business Questions and SQL Answers

### Q1: Total cleaned delivered orders

**SQL Query:**

```sql
SELECT
    COUNT(*) AS delivered_orders
FROM orders
```

**Result:**

```text
 delivered_orders
           316981
```

### Q2: Net GMV by city since launch

**SQL Query:**

```sql
SELECT
    RANK() OVER (
        ORDER BY SUM(net_gmv) DESC
    ) AS city_rank,
    city,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM post_launch_orders
GROUP BY city
ORDER BY city_rank
```

**Result:**

```text
 city_rank      city     net_gmv
         1 Bengaluru 32123771.74
         2    Mumbai 29164027.49
         3  Gurugram 17017372.66
         4 Hyderabad 16815852.52
```

### Q3: Night order share since launch

**SQL Query:**

```sql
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
FROM post_launch_orders
```

**Result:**

```text
 total_orders  night_orders  night_order_share_pct
       173726       29343.0                  16.89
```

### Q4: Average order value by hour band

**SQL Query:**

```sql
SELECT
    hour_band,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM post_launch_orders
GROUP BY hour_band
ORDER BY hour_band
```

**Result:**

```text
hour_band  average_order_value
      Day               575.30
    Night               475.08
```

### Q5: On-time delivery percentage

**SQL Query:**

```sql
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
ORDER BY hour_band
```

**Result:**

```text
hour_band  total_orders  on_time_orders  on_time_pct
      Day        144383         96136.0        66.58
    Night         29343         23566.0        80.31
```

### Q6: Contribution margin per order

**SQL Query:**

```sql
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
ORDER BY hour_band
```

**Result:**

```text
hour_band  total_orders  total_contribution_margin  cm_per_order
      Day      144383.0                14030313.76         97.17
    Night       29343.0                 -631513.43        -21.52
```

### Q7: Lowest-margin night city

**SQL Query:**

```sql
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
LIMIT 1
```

**Result:**

```text
     city  total_orders  contribution_margin  cm_per_order
Hyderabad          5061           -263896.17        -52.14
```

### Q8: Night customer repeat rate

**SQL Query:**

```sql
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

FROM customer_night_orders
```

**Result:**

```text
 unique_night_customers  repeat_customers  night_repeat_rate_pct
                   8968            7687.0                  85.72
```

### Q9: Refund rate by hour band

**SQL Query:**

```sql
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
ORDER BY hour_band
```

**Result:**

```text
hour_band   gross_gmv  refunded_gmv  refund_rate_pct
      Day 83063651.18    1503782.75             1.81
    Night 13940154.26     378998.28             2.72
```

### Q10: Duplicate order rows removed

**SQL Query:**

```sql
SELECT
    COUNT(*) AS duplicate_rows_removed
FROM removed_duplicates
```

**Result:**

```text
 duplicate_rows_removed
                   3702
```

### Q11: Raw UTC timestamp rows

**SQL Query:**

```sql
SELECT
    COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE RIGHT(created_at, 1) = 'Z'
```

**Result:**

```text
 raw_utc_rows
       102224
```

### Q12: Night orders per assigned user and lift

**SQL Query:**

```sql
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
ORDER BY g.experiment_group
```

**Result:**

```text
experiment_group  assigned_users  total_night_orders  night_orders_per_user  lift_vs_control_pct
         control           20902             13589.0               0.650129                 0.00
   free_delivery           21098             15754.0               0.746706                14.85
```
