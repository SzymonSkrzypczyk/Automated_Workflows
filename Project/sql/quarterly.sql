-- Decision: Which cities lack a usable summer date in this quarter? Check gaps.
SELECT city,count(DISTINCT CASE WHEN state='accepted' AND day>=:start AND day<:stop THEN day END) AS usable_dates
FROM observations WHERE run=:run AND year=CAST(substr(:start,1,4) AS INTEGER) GROUP BY city;
