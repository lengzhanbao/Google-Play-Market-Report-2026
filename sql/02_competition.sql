-- HHI on the 0-10,000 scale, and CR4/CR10 for apps and developer portfolios.
WITH units AS (
    SELECT genre, 'app' AS unit, app_id AS entity, install_floor AS proxy
    FROM apps
    UNION ALL
    SELECT genre, 'dev', developer_key, SUM(install_floor)
    FROM apps
    GROUP BY genre, developer_key
), ranked AS (
    SELECT genre, unit,
           ROW_NUMBER() OVER (PARTITION BY genre, unit ORDER BY proxy DESC, entity) AS rank,
           1.0 * proxy / SUM(proxy) OVER (PARTITION BY genre, unit) AS share
    FROM units
), concentration AS (
    SELECT genre, unit, 10000 * SUM(share * share) AS hhi,
           SUM(CASE WHEN rank <= 4 THEN share ELSE 0 END) AS cr4,
           SUM(CASE WHEN rank <= 10 THEN share ELSE 0 END) AS cr10
    FROM ranked
    GROUP BY genre, unit
)
SELECT app.genre, app.hhi AS app_hhi, app.cr4 AS app_cr4, app.cr10 AS app_cr10,
       dev.hhi AS dev_hhi, dev.cr4 AS dev_cr4, dev.cr10 AS dev_cr10
FROM concentration AS app
JOIN concentration AS dev ON app.genre = dev.genre
WHERE app.unit = 'app' AND dev.unit = 'dev'
ORDER BY app_hhi DESC;
