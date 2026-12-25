-- Decision: Why were candidate scenes withheld? Investigate each cause.
SELECT a.state,a.reason,count(*) AS attempts
FROM assessments a JOIN measurements m USING(attempt)
WHERE a.run=:run AND coalesce(json_extract(m.result,'$.date'),json_extract(m.result,'$.year')||'-08-31')>=:start
AND coalesce(json_extract(m.result,'$.date'),json_extract(m.result,'$.year')||'-08-31')<:stop
GROUP BY a.state,a.reason ORDER BY attempts DESC;
