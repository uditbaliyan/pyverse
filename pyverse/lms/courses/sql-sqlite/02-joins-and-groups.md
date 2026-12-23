---
title: Joins and grouping
minutes: 15
---

A `LEFT JOIN` keeps every row on the left, even without a match. `GROUP BY` makes one row per group.

```sql
SELECT d.name, COUNT(e.id) AS people
FROM dept d
LEFT JOIN emp e ON e.dept_id = d.id
GROUP BY d.id;
```

Now solve the challenges in the [SQLite playground](/playground/sqlite/).
