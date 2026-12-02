const assert = require("node:assert");
const path = require("node:path");
global.window = {}; global.document = { addEventListener() {} };
const { migrate } = require(path.resolve(__dirname, "../../static/js/progress-shim.js"));
const map = { q1: "mcq:a-11111111", q2: "mcq:a-22222222" };
const out = migrate({ q1: true, p_other: true }, map);
assert.deepStrictEqual(out, { q1: true, p_other: true, "mcq:a-11111111": true }); // old key kept
assert.deepStrictEqual(migrate(out, map), out); // idempotent
assert.deepStrictEqual(migrate({}, map), {});
console.log("ok");
