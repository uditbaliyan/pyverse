---
title: SORT and LIMIT
minutes: 10
---

`SORT` orders documents and `LIMIT` keeps the first few.

```javascript
FOR u IN users
  SORT u.age DESC
  LIMIT 2
  RETURN u.name
```

Try it in the [AQL playground](/playground/aql/).
