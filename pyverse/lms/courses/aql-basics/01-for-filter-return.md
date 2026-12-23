---
title: FOR, FILTER, RETURN
minutes: 15
---

AQL loops over a collection, keeps what matches and returns any shape you like.

```javascript
FOR u IN users
  FILTER u.city == "Delhi"
  RETURN {name: u.name}
```

`COLLECT` groups documents. Practise in the [AQL playground](/playground/aql/).
