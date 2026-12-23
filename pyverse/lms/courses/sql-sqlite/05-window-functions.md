---
title: Window functions
minutes: 10
---

A window function ranks or totals rows without collapsing them.

```sql
SELECT name, DENSE_RANK() OVER (ORDER BY salary DESC) AS place
FROM emp;
```

Try it in the [SQLite playground](/playground/sqlite/).
