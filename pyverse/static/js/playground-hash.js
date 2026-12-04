/* Shareable playground state: `#code=<tag>.<body>` and nothing else.
 *
 *   tag "z": body is raw-deflate (CompressionStream "deflate-raw"), base64url
 *   tag "b": body is plain UTF-8, base64url   (fallback: no CompressionStream)
 *
 * base64url is unpadded. pyverse/playground/hashcodec.py writes the same format
 * for server-rendered links, so either side can read the other's output.
 *
 *   PlaygroundHash.encode(code)  -> Promise<"z.xxxx" | "b.xxxx">
 *   PlaygroundHash.decode(hash)  -> Promise<string | null>   (null: absent or unreadable)
 *   PlaygroundHash.MAX_DECODED   -> cap on the decoded text, a guard against decompression bombs
 */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.PlaygroundHash = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var MAX_DECODED = 100000;

  function toBase64Url(bytes) {
    var binary = "";
    for (var i = 0; i < bytes.length; i += 1) binary += String.fromCharCode(bytes[i]);
    return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }

  function fromBase64Url(text) {
    var padded = text.replace(/-/g, "+").replace(/_/g, "/");
    while (padded.length % 4) padded += "=";
    var binary = atob(padded);
    var bytes = new Uint8Array(binary.length);
    for (var i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
    return bytes;
  }

  function hasStreams() {
    return typeof CompressionStream === "function" && typeof DecompressionStream === "function";
  }

  function deflate(bytes) {
    var stream = new CompressionStream("deflate-raw");
    var writer = stream.writable.getWriter();
    writer.write(bytes);
    writer.close();
    return new Response(stream.readable).arrayBuffer().then(function (buffer) {
      return new Uint8Array(buffer);
    });
  }

  // Inflate, stopping once the output passes `limit` bytes.
  function inflate(bytes, limit) {
    var stream = new DecompressionStream("deflate-raw");
    var writer = stream.writable.getWriter();
    writer.write(bytes).catch(function () {});
    writer.close().catch(function () {});
    var reader = stream.readable.getReader();
    var chunks = [];
    var total = 0;
    function pump() {
      return reader.read().then(function (step) {
        if (step.done) return chunks;
        total += step.value.length;
        if (total > limit) {
          reader.cancel();
          throw new Error("too large");
        }
        chunks.push(step.value);
        return pump();
      });
    }
    return pump().then(function (parts) {
      var out = new Uint8Array(total);
      var at = 0;
      parts.forEach(function (part) {
        out.set(part, at);
        at += part.length;
      });
      return out;
    });
  }

  function encode(code) {
    var raw = new TextEncoder().encode(code);
    var plain = "b." + toBase64Url(raw);
    if (!hasStreams()) return Promise.resolve(plain);
    return deflate(raw).then(
      function (packed) {
        var small = "z." + toBase64Url(packed);
        return small.length < plain.length ? small : plain;
      },
      function () {
        return plain;
      }
    );
  }

  function valueOf(hash) {
    var text = String(hash || "").replace(/^#/, "");
    if (text.indexOf("code=") !== 0) return null;
    var match = /^([zb])\.([A-Za-z0-9_-]*)$/.exec(text.slice(5));
    return match ? { tag: match[1], body: match[2] } : null;
  }

  function decode(hash) {
    var parsed = valueOf(hash);
    if (!parsed) return Promise.resolve(null);
    var bytes;
    try {
      bytes = fromBase64Url(parsed.body);
    } catch (error) {
      return Promise.resolve(null);
    }
    var text = function (data) {
      return new TextDecoder("utf-8", { fatal: true }).decode(data);
    };
    if (parsed.tag === "b") {
      try {
        return Promise.resolve(bytes.length > MAX_DECODED ? null : text(bytes));
      } catch (error) {
        return Promise.resolve(null);
      }
    }
    if (!hasStreams()) return Promise.resolve(null);
    return inflate(bytes, MAX_DECODED).then(text).catch(function () {
      return null;
    });
  }

  return { encode: encode, decode: decode, MAX_DECODED: MAX_DECODED };
});
