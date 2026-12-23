---
title: Unique results
minutes: 10
---

`RETURN DISTINCT` drops repeated values.

```javascript
FOR u IN users
  RETURN DISTINCT u.city
```

Try it in the [AQL playground](/playground/aql/).
