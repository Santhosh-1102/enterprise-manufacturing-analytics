-- Enterprise Manufacturing Intelligence Platform
-- 22 Production-Grade PostgreSQL Analytical Queries (Joins, CTEs, Subqueries, Window Functions)

-- 1. Factory-wise production volume, yield, and defect rate
SELECT
    f.factory_id,
    f.factory_name,
    f.region,
    COUNT(p.production_id) AS total_batches,
    SUM(p.units_produced) AS total_units_produced,
    SUM(p.units_passed) AS total_units_passed,
    SUM(p.units_failed) AS total_units_failed,
    ROUND(SUM(p.units_passed)::NUMERIC / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS first_pass_yield_pct,
    ROUND(SUM(p.units_failed)::NUMERIC / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS defect_rate_pct
FROM factories f
JOIN production p ON f.factory_id = p.factory_id
GROUP BY f.factory_id, f.factory_name, f.region
ORDER BY first_pass_yield_pct DESC;

-- 2. Monthly production and defect trends with month-over-month delta (Window Function)
WITH monthly_stats AS (
    SELECT
        DATE_TRUNC('month', production_date)::DATE AS month_start,
        SUM(units_produced) AS units_produced,
        SUM(units_failed) AS units_failed,
        ROUND(SUM(units_failed)::NUMERIC / NULLIF(SUM(units_produced), 0) * 100, 3) AS defect_rate_pct
    FROM production
    GROUP BY DATE_TRUNC('month', production_date)
)
SELECT
    month_start,
    units_produced,
    units_failed,
    defect_rate_pct,
    LAG(defect_rate_pct) OVER (ORDER BY month_start) AS prev_month_defect_rate,
    ROUND(defect_rate_pct - LAG(defect_rate_pct) OVER (ORDER BY month_start), 3) AS defect_rate_mom_change
FROM monthly_stats
ORDER BY month_start;

-- 3. Top-performing production lines ranked within each factory (Window RANK)
WITH line_perf AS (
    SELECT
        p.factory_id,
        f.factory_name,
        p.production_line,
        SUM(p.units_produced) AS total_units,
        ROUND(SUM(p.units_passed)::NUMERIC / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS yield_pct,
        ROUND(AVG(p.units_produced / NULLIF(p.production_duration, 0)), 2) AS avg_units_per_hour
    FROM production p
    JOIN factories f ON p.factory_id = f.factory_id
    GROUP BY p.factory_id, f.factory_name, p.production_line
)
SELECT
    *,
    DENSE_RANK() OVER (PARTITION BY factory_id ORDER BY yield_pct DESC) AS line_yield_rank
FROM line_perf
ORDER BY factory_id, line_yield_rank;

-- 4. Daily production efficiency and 7-day rolling output average
WITH daily_prod AS (
    SELECT
        production_date,
        SUM(units_produced) AS daily_units,
        SUM(units_passed) AS daily_passed,
        ROUND(SUM(units_passed)::NUMERIC / NULLIF(SUM(units_produced), 0) * 100, 2) AS daily_efficiency_pct
    FROM production
    GROUP BY production_date
)
SELECT
    production_date,
    daily_units,
    daily_passed,
    daily_efficiency_pct,
    ROUND(AVG(daily_units) OVER (ORDER BY production_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS rolling_7d_units
FROM daily_prod
ORDER BY production_date;

-- 5. Recurring defect analysis by defect_type and severity
SELECT
    defect_type,
    defect_severity,
    COUNT(*) AS inspection_events,
    SUM(defect_count) AS total_defects,
    ROUND(AVG(defect_count), 2) AS avg_defects_per_event,
    ROUND(SUM(defect_count)::NUMERIC / SUM(SUM(defect_count)) OVER () * 100, 2) AS share_of_total_defects_pct
FROM quality_inspections
WHERE defect_type <> 'None'
GROUP BY defect_type, defect_severity
ORDER BY total_defects DESC;

-- 6. Factory and production line defect hotspot matrix
SELECT
    p.factory_id,
    p.production_line,
    qi.defect_type,
    COUNT(*) AS defect_incidents,
    SUM(qi.defect_count) AS total_defects
FROM quality_inspections qi
JOIN production p ON qi.production_id = p.production_id
WHERE qi.defect_type <> 'None'
GROUP BY p.factory_id, p.production_line, qi.defect_type
ORDER BY total_defects DESC
LIMIT 25;

-- 7. Shift-level production efficiency and cycle duration comparison
SELECT
    factory_id,
    shift,
    COUNT(*) AS batch_count,
    ROUND(AVG(units_produced), 1) AS avg_batch_size,
    ROUND(AVG(production_duration), 2) AS avg_duration_hr,
    ROUND(SUM(units_passed)::NUMERIC / NULLIF(SUM(units_produced), 0) * 100, 2) AS yield_pct
FROM production
GROUP BY factory_id, shift
ORDER BY factory_id, yield_pct ASC;

-- 8. Supplier delivery timeliness, shortage rate, and quality comparison
SELECT
    supplier_id,
    supplier_name,
    component_name,
    COUNT(*) AS total_deliveries,
    ROUND(AVG(CASE WHEN delivery_date <= expected_delivery_date THEN 100.0 ELSE 0.0 END), 2) AS on_time_delivery_pct,
    SUM(quantity_ordered - quantity_received) AS total_shortage_units,
    ROUND(SUM(quantity_ordered - quantity_received)::NUMERIC / NULLIF(SUM(quantity_ordered), 0) * 100, 2) AS shortage_pct,
    ROUND(AVG(quality_rating), 2) AS avg_quality_rating
FROM suppliers
GROUP BY supplier_id, supplier_name, component_name
ORDER BY avg_quality_rating ASC, on_time_delivery_pct ASC;

-- 9. H1 vs H2 supplier quality & on-time delivery degradation check (CTE)
WITH half_year_sup AS (
    SELECT
        supplier_id,
        supplier_name,
        CASE WHEN EXTRACT(MONTH FROM expected_delivery_date) <= 6 THEN 'H1' ELSE 'H2' END AS half_year,
        ROUND(AVG(quality_rating), 2) AS avg_rating,
        ROUND(AVG(CASE WHEN delivery_date <= expected_delivery_date THEN 100.0 ELSE 0.0 END), 2) AS otd_pct
    FROM suppliers
    GROUP BY supplier_id, supplier_name, CASE WHEN EXTRACT(MONTH FROM expected_delivery_date) <= 6 THEN 'H1' ELSE 'H2' END
)
SELECT
    h1.supplier_id,
    h1.supplier_name,
    h1.avg_rating AS h1_rating,
    h2.avg_rating AS h2_rating,
    ROUND(h2.avg_rating - h1.avg_rating, 2) AS rating_change,
    h1.otd_pct AS h1_otd_pct,
    h2.otd_pct AS h2_otd_pct
FROM half_year_sup h1
JOIN half_year_sup h2 ON h1.supplier_id = h2.supplier_id AND h1.half_year = 'H1' AND h2.half_year = 'H2'
ORDER BY rating_change ASC;

-- 10. Machine availability and downtime analysis by factory
SELECT
    f.factory_id,
    f.factory_name,
    COUNT(DISTINCT mp.machine_id) AS machines_monitored,
    ROUND(AVG(mp.operating_hours), 2) AS avg_operating_hours,
    ROUND(SUM(mp.downtime_hours), 2) AS total_downtime_hours,
    ROUND(AVG(mp.downtime_hours), 2) AS avg_downtime_hours,
    ROUND(SUM(mp.operating_hours) / NULLIF(SUM(mp.operating_hours + mp.downtime_hours), 0) * 100, 2) AS availability_pct
FROM machine_performance mp
JOIN factories f ON mp.factory_id = f.factory_id
GROUP BY f.factory_id, f.factory_name
ORDER BY availability_pct ASC;

-- 11. Top 15 machines with highest thermal or vibration readings
SELECT
    machine_id,
    factory_id,
    COUNT(*) AS telemetry_logs,
    ROUND(AVG(temperature), 2) AS avg_temp_c,
    MAX(temperature) AS max_temp_c,
    ROUND(AVG(vibration_level), 2) AS avg_vibration,
    SUM(CASE WHEN machine_status = 'Degraded' THEN 1 ELSE 0 END) AS degraded_events
FROM machine_performance
GROUP BY machine_id, factory_id
ORDER BY avg_temp_c DESC, avg_vibration DESC
LIMIT 15;

-- 12. Correlated inspection defect rate alongside machine telemetry by factory & month
WITH prod_monthly AS (
    SELECT
        factory_id,
        DATE_TRUNC('month', production_date)::DATE AS month_start,
        ROUND(SUM(units_failed)::NUMERIC / NULLIF(SUM(units_produced), 0) * 100, 2) AS defect_rate_pct
    FROM production
    GROUP BY factory_id, DATE_TRUNC('month', production_date)
),
machine_monthly AS (
    SELECT
        factory_id,
        DATE_TRUNC('month', maintenance_date)::DATE AS month_start,
        ROUND(AVG(temperature), 2) AS avg_temp,
        ROUND(AVG(vibration_level), 2) AS avg_vibration,
        ROUND(AVG(downtime_hours), 2) AS avg_downtime
    FROM machine_performance
    GROUP BY factory_id, DATE_TRUNC('month', maintenance_date)
)
SELECT
    pm.factory_id,
    pm.month_start,
    pm.defect_rate_pct,
    mm.avg_temp,
    mm.avg_vibration,
    mm.avg_downtime
FROM prod_monthly pm
JOIN machine_monthly mm ON pm.factory_id = mm.factory_id AND pm.month_start = mm.month_start
ORDER BY pm.defect_rate_pct DESC
LIMIT 20;

-- 13. Factory daily capacity utilization vs configured production_capacity
WITH daily_factory AS (
    SELECT
        p.factory_id,
        p.production_date,
        SUM(p.units_produced) AS daily_output
    FROM production p
    GROUP BY p.factory_id, p.production_date
)
SELECT
    f.factory_id,
    f.factory_name,
    f.production_capacity AS daily_capacity,
    ROUND(AVG(df.daily_output), 1) AS avg_daily_output,
    ROUND(AVG(df.daily_output) / NULLIF(f.production_capacity, 0) * 100, 2) AS capacity_utilization_pct
FROM factories f
JOIN daily_factory df ON f.factory_id = df.factory_id
GROUP BY f.factory_id, f.factory_name, f.production_capacity
ORDER BY capacity_utilization_pct DESC;

-- 14. Product-level yield, rejection rate, and inspection failure breakdown
SELECT
    p.product_id,
    SUM(p.units_produced) AS total_produced,
    SUM(p.units_failed) AS total_failed,
    ROUND(SUM(p.units_passed)::NUMERIC / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS first_pass_yield_pct,
    COUNT(qi.inspection_id) FILTER (WHERE qi.inspection_status = 'Fail') AS failed_inspections,
    COUNT(qi.inspection_id) FILTER (WHERE qi.inspection_status = 'Rework') AS rework_inspections
FROM production p
LEFT JOIN quality_inspections qi ON p.production_id = qi.production_id
GROUP BY p.product_id
ORDER BY first_pass_yield_pct ASC;

-- 15. Above-average defect batches (Subquery comparison against global mean)
SELECT
    p.production_id,
    p.factory_id,
    p.production_line,
    p.product_id,
    p.production_date,
    p.units_produced,
    p.units_failed,
    ROUND(p.units_failed::NUMERIC / p.units_produced * 100, 2) AS batch_defect_pct
FROM production p
WHERE (p.units_failed::NUMERIC / p.units_produced) > (
    SELECT AVG(units_failed::NUMERIC / units_produced) * 2.5 FROM production
)
ORDER BY batch_defect_pct DESC
LIMIT 50;

-- 16. Operator yield consistency and batch throughput ranking
SELECT
    operator_id,
    COUNT(*) AS batches_run,
    SUM(units_produced) AS total_units,
    ROUND(SUM(units_passed)::NUMERIC / NULLIF(SUM(units_produced), 0) * 100, 2) AS yield_pct,
    RANK() OVER (ORDER BY SUM(units_passed)::NUMERIC / NULLIF(SUM(units_produced), 0) DESC) AS yield_rank
FROM production
GROUP BY operator_id
HAVING COUNT(*) >= 100
ORDER BY yield_pct ASC
LIMIT 20;

-- 17. Inspection rework vs scrap (Fail) conversion ratio by factory
SELECT
    p.factory_id,
    COUNT(*) FILTER (WHERE qi.inspection_status = 'Fail') AS fail_count,
    COUNT(*) FILTER (WHERE qi.inspection_status = 'Rework') AS rework_count,
    COUNT(*) FILTER (WHERE qi.inspection_status = 'Pass') AS pass_count,
    ROUND(
        COUNT(*) FILTER (WHERE qi.inspection_status = 'Fail')::NUMERIC
        / NULLIF(COUNT(*), 0) * 100, 2
    ) AS rejection_rate_pct
FROM quality_inspections qi
JOIN production p ON qi.production_id = p.production_id
GROUP BY p.factory_id
ORDER BY rejection_rate_pct DESC;

-- 18. Cumulative monthly production volume per factory (Window SUM)
WITH factory_months AS (
    SELECT
        factory_id,
        DATE_TRUNC('month', production_date)::DATE AS month_start,
        SUM(units_produced) AS monthly_units
    FROM production
    GROUP BY factory_id, DATE_TRUNC('month', production_date)
)
SELECT
    factory_id,
    month_start,
    monthly_units,
    SUM(monthly_units) OVER (PARTITION BY factory_id ORDER BY month_start) AS ytd_cumulative_units
FROM factory_months
ORDER BY factory_id, month_start;

-- 19. Machine downtime spikes (> 5 hours in a single log) by factory and status
SELECT
    factory_id,
    machine_status,
    COUNT(*) AS high_downtime_events,
    ROUND(AVG(downtime_hours), 2) AS avg_downtime_hr,
    MAX(downtime_hours) AS max_downtime_hr
FROM machine_performance
WHERE downtime_hours > 5.0
GROUP BY factory_id, machine_status
ORDER BY high_downtime_events DESC;

-- 20. Weekend vs weekday production yield comparison
SELECT
    CASE WHEN EXTRACT(ISODOW FROM production_date) IN (6, 7) THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    COUNT(*) AS total_batches,
    SUM(units_produced) AS total_units,
    ROUND(SUM(units_passed)::NUMERIC / NULLIF(SUM(units_produced), 0) * 100, 2) AS yield_pct,
    ROUND(AVG(production_duration), 2) AS avg_duration_hr
FROM production
GROUP BY CASE WHEN EXTRACT(ISODOW FROM production_date) IN (6, 7) THEN 'Weekend' ELSE 'Weekday' END;

-- 21. Parameterized factory-level drill-down template (used via SQLAlchemy bind parameters)
-- Parameters: :factory_id, :start_date, :end_date
SELECT
    p.production_line,
    p.product_id,
    COUNT(*) AS batches,
    SUM(p.units_produced) AS units_produced,
    SUM(p.units_failed) AS units_failed,
    ROUND(SUM(p.units_passed)::NUMERIC / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS yield_pct
FROM production p
WHERE p.factory_id = :factory_id
  AND p.production_date BETWEEN :start_date AND :end_date
GROUP BY p.production_line, p.product_id
ORDER BY yield_pct ASC;

-- 22. Quarterly regional manufacturing scorecard
SELECT
    f.region,
    DATE_TRUNC('quarter', p.production_date)::DATE AS quarter_start,
    SUM(p.units_produced) AS total_units,
    ROUND(SUM(p.units_passed)::NUMERIC / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS yield_pct,
    ROUND(AVG(p.production_duration), 2) AS avg_duration_hr
FROM production p
JOIN factories f ON p.factory_id = f.factory_id
GROUP BY f.region, DATE_TRUNC('quarter', p.production_date)
ORDER BY f.region, quarter_start;
