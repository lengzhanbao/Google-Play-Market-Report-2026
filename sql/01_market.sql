-- Category supply, observed install-floor scale and 100K+ reach.
SELECT genre,
       COUNT(*) AS apps,
       SUM(install_floor) AS install_floor,
       1.0 * SUM(install_floor) / SUM(SUM(install_floor)) OVER () AS floor_share,
       AVG(CASE WHEN install_floor >= 100000 THEN 1.0 ELSE 0.0 END) AS reach_100k,
       1.0 * COUNT(score) / COUNT(*) AS rated_share
FROM apps
GROUP BY genre
ORDER BY apps DESC, genre;
