---
title: Aggregates and HAVING
minutes: 10
---

`COUNT`, `SUM` and `AVG` summarise rows. `HAVING` filters the groups afterwards.

```sql
SELECT dept_id, AVG(salary) FROM emp
GROUP BY dept_id
HAVING COUNT(*) > 1;
```

Try it in the [SQLite playground](/playground/sqlite/).
