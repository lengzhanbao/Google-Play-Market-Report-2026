-- Cross-tab of monetization configurations and scale by genre.
WITH flags AS (
    SELECT genre, score, install_floor,
           CASE
               WHEN free = 0 THEN 'Paid download'
               WHEN free IS NULL OR contains_ads IS NULL OR offers_iap IS NULL THEN 'Unknown'
               WHEN contains_ads = 1 AND offers_iap = 1 THEN 'Ads + IAP'
               WHEN contains_ads = 1 THEN 'Ads only'
               WHEN offers_iap = 1 THEN 'IAP only'
               ELSE 'Free basic'
           END AS mode
    FROM apps
)
SELECT genre, mode, COUNT(*) AS apps,
       1.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY genre) AS genre_share,
       COUNT(score) AS rated, AVG(score) AS mean_score,
       AVG(CASE WHEN install_floor >= 1000000 THEN 1.0 ELSE 0.0 END) AS reach_1m
FROM flags
GROUP BY genre, mode
ORDER BY genre, apps DESC;
