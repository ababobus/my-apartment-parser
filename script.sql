SELECT
    region,
    COUNT(*) AS developers_count,
    SUM(construction_volume_sqm) AS total_volume_sqm,
    ROUND(AVG(delayed_pct)::numeric, 2) AS avg_delayed_pct
FROM public.erz_developers_regions
GROUP BY region
ORDER BY total_volume_sqm DESC;


WITH ranked AS (
    SELECT
        region,
        rank,
        developer_name,
        construction_volume_sqm,
        ROUND(
            (construction_volume_sqm * 100.0 / SUM(construction_volume_sqm) OVER (PARTITION BY region))::numeric,
            2
        ) AS calc_share_pct
    FROM public.erz_developers_regions
    WHERE region != 'РФ (весь рынок)'
)
SELECT
    region,
    SUM(calc_share_pct) AS top5_market_share_pct
FROM ranked
WHERE rank <= 5
GROUP BY region
ORDER BY top5_market_share_pct DESC;

SELECT
    region,
    rank,
    developer_name,
    construction_volume_sqm,
    zhk_count,
    houses_count
FROM public.erz_developers_regions
WHERE region != 'РФ (весь рынок)'
  AND construction_volume_sqm >= 300000
  AND COALESCE(delayed_pct, 0) = 0
ORDER BY construction_volume_sqm DESC;


CREATE OR REPLACE VIEW public.v_developers_dashboard AS
SELECT
    region,
    rank,
    developer_name,
    construction_volume_sqm,
    COALESCE(delayed_volume_sqm, 0) AS delayed_volume_sqm,
    COALESCE(delayed_pct, 0) AS delayed_pct,
    COALESCE(avg_delay_months, 0) AS avg_delay_months,
    zhk_count,
    houses_count,
    region_share_pct,
    -- Средняя площадь одного ЖК (м²)
    ROUND((construction_volume_sqm / NULLIF(zhk_count, 0))::numeric, 0) AS avg_sqm_per_zhk,
    -- Средняя площадь одного многоквартирного дома (м²)
    ROUND((construction_volume_sqm / NULLIF(houses_count, 0))::numeric, 0) AS avg_sqm_per_house,
    -- Сегментация застройщика по масштабу строительства
    CASE
        WHEN construction_volume_sqm >= 1000000 THEN 'Крупнейший (от 1 млн м²)'
        WHEN construction_volume_sqm >= 300000 THEN 'Крупный (300 тыс. – 1 млн м²)'
        ELSE 'Средний / Нишевый (до 300 тыс. м²)'
    END AS developer_tier,
    -- Категория надежности по доле переноса сроков
    CASE
        WHEN COALESCE(delayed_pct, 0) = 0 THEN 'Без задержек (0%)'
        WHEN delayed_pct <= 5 THEN 'Низкий риск (до 5%)'
        WHEN delayed_pct <= 20 THEN 'Средний риск (5–20%)'
        ELSE 'Высокий риск (более 20%)'
    END AS reliability_status
FROM public.erz_developers_regions
WHERE region != 'РФ (весь рынок)';

