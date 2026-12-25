-- Decision: What is usable at week close? Carry forward the last accepted date.
WITH available AS (
 SELECT city,day,attempt,clear,total,row_number() OVER(PARTITION BY city ORDER BY day DESC) AS seq
 FROM observations WHERE run=:run AND day<:stop AND state='accepted'
)
SELECT c.city,a.day,a.clear,a.total,a.attempt,CAST(julianday(:stop)-1-julianday(a.day) AS INTEGER) AS age_days
FROM (SELECT DISTINCT city FROM observations WHERE run=:run) c LEFT JOIN available a ON a.city=c.city AND seq=1 ORDER BY c.city;
