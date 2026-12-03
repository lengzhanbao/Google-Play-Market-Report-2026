-- Publisher portfolio size and dependency. Output aggregates across publishers.
WITH portfolio AS (
    SELECT developer_key, COUNT(*) AS apps, COUNT(DISTINCT genre) AS genres,
           SUM(install_floor) AS install_floor,
           1.0 * MAX(install_floor) / SUM(install_floor) AS top_app_share,
           AVG(CASE WHEN maintenance_days IS NULL THEN NULL
                    WHEN maintenance_days <= 90 THEN 1.0 ELSE 0.0 END) AS updated_90
    FROM apps
    GROUP BY developer_key
), bins AS (
    SELECT *, CASE WHEN apps = 1 THEN '1' WHEN apps <= 4 THEN '2–4'
                   WHEN apps <= 19 THEN '5–19' ELSE '20+' END AS portfolio_size
    FROM portfolio
)
SELECT portfolio_size, COUNT(*) AS developers, SUM(apps) AS apps,
       AVG(genres) AS mean_genres, SUM(install_floor) AS install_floor,
       AVG(top_app_share) AS mean_top_app_share, AVG(updated_90) AS mean_updated_90
FROM bins
GROUP BY portfolio_size
ORDER BY MIN(apps);
