---
title: Grouping with COLLECT
minutes: 10
---

`COLLECT` groups documents and can count each group.

```javascript
FOR u IN users
  COLLECT city = u.city WITH COUNT INTO n
  RETURN {city: city, n: n}
```

Try it in the [AQL playground](/playground/aql/).
