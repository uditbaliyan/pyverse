// Run by test_hash.py: node hash.test.js <spec.json>. Last stdout line: JSON of JS-encoded values.
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

const Hash = require(path.resolve(__dirname, "../../static/js/playground-hash.js"));
const spec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));

(async () => {
  for (const { code, py } of spec) {
    assert.strictEqual(await Hash.decode("#code=" + py), code, "python -> js");
    assert.strictEqual(await Hash.decode("code=" + py), code, "no leading #");
  }
  const encoded = [];
  for (const { code } of spec) {
    const value = await Hash.encode(code);
    assert.match(value, /^[zb]\.[A-Za-z0-9_-]*$/);
    assert.strictEqual(await Hash.decode("#code=" + value), code, "js round trip");
    encoded.push(value);
  }
  // Absent or unreadable state is null, never a throw.
  for (const bad of ["", "#", "#other=1", "#code=", "#code=q.AAAA", "#code=z.!!!", "#code=z.AAAA", "#code=b.%%%"]) {
    assert.strictEqual(await Hash.decode(bad), null, JSON.stringify(bad));
  }
  // A small payload that inflates past the cap is refused (decompression bomb).
  const bomb = await Hash.encode("a".repeat(Hash.MAX_DECODED + 1000));
  assert.strictEqual(bomb[0], "z");
  assert.strictEqual(await Hash.decode("#code=" + bomb), null);
  console.log(JSON.stringify(encoded));
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
