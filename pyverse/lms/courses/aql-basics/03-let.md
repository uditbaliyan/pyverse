---
title: Naming values with LET
minutes: 10
---

`LET` names a value you can reuse.

```javascript
FOR u IN users
  LET next = u.age + 1
  RETURN {name: u.name, next: next}
```

Try it in the [AQL playground](/playground/aql/).
