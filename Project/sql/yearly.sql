-- Decision: Did all nine cities pass? Inspect missing, review and rejected cases.
SELECT year,state,count(*) AS cities,(SELECT count(*) FROM observations x WHERE x.run=:run AND x.year=o.year) AS expected
FROM observations o WHERE run=:run AND year||'-08-31'>=:start AND year||'-08-31'<:stop GROUP BY year,state;
