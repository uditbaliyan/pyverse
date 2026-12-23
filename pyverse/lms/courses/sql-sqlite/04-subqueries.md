---
title: Subqueries
minutes: 10
---

A query in brackets can supply a value to the query around it.

```sql
SELECT name FROM emp
WHERE salary > (SELECT AVG(salary) FROM emp);
```

Try it in the [SQLite playground](/playground/sqlite/).
