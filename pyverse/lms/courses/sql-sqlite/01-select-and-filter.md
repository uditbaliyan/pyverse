---
title: SELECT and filter
minutes: 15
---

`SELECT` picks columns, `WHERE` picks rows and `ORDER BY` sorts them.

```sql
SELECT name, salary FROM emp
WHERE salary > 80
ORDER BY salary DESC;
```

Try it in the [SQLite playground](/playground/sqlite/).
