/* Each algorithm records frames; the player just draws frame number `at`. */
(function (root) {
  "use strict";
  var W = 12, H = 8;

  function arrayFrames(algo, input, target) {
    var a = input.slice(), frames = [];
    function show(marks, msg) { frames.push({ a: a.slice(), marks: marks, msg: msg }); }
    function swap(i, j) {
      var t = a[i]; a[i] = a[j]; a[j] = t;
      show([i, j], "Swap positions " + i + " and " + j);
    }
    function compare(i, j) { show([i, j], "Compare " + a[i] + " and " + a[j]); }
    var i, j, k, n = a.length;
    function write(i, v) { a[i] = v; show([i], "Write " + v + " at position " + i); }
    function order(i, j) { compare(i, j); if (a[i] > a[j]) { swap(i, j); return true; } return false; }
    function look(i) { show([i], "Check " + a[i]); return a[i]; }
    function binary(lo, hi) {
      while (lo <= hi) {
        var m = (lo + hi) >> 1;
        if (look(m) === target) return;
        if (a[m] < target) lo = m + 1; else hi = m - 1;
      }
    }
    var more = {
      "heap-sort": function () {
        function sink(i, end) {
          for (var c = 2 * i + 1; c < end; i = c, c = 2 * i + 1) {
            if (c + 1 < end && a[c + 1] > a[c]) c++;
            if (!order(c, i) && a[c] <= a[i]) return;
          }
        }
        // order(c, i) swaps when the child is larger
        for (i = (n >> 1) - 1; i >= 0; i--) sink(i, n);
        for (j = n - 1; j > 0; j--) { swap(0, j); sink(0, j); }
      },
      "shell-sort": function () {
        for (var g = n >> 1; g; g >>= 1) for (i = g; i < n; i++) for (j = i; j >= g && order(j - g, j); j -= g);
      },
      "cocktail-sort": function () {
        for (var lo = 0, hi = n - 1; lo < hi; lo++, hi--) {
          for (i = lo; i < hi; i++) order(i, i + 1);
          for (i = hi - 1; i > lo; i--) order(i - 1, i);
        }
      },
      "comb-sort": function () {
        var g = n, moved = true;
        while (g > 1 || moved) {
          g = Math.max(1, Math.floor(g / 1.3)); moved = false;
          for (i = 0; i + g < n; i++) moved = order(i, i + g) || moved;
        }
      },
      "gnome-sort": function () { for (i = 1; i < n; ) i = i > 0 && order(i - 1, i) ? i - 1 || 1 : i + 1; },
      "odd-even-sort": function () {
        for (var moved = true; moved; ) {
          moved = false;
          for (j = 1; j >= 0; j--) for (i = j; i + 1 < n; i += 2) moved = order(i, i + 1) || moved;
        }
      },
      "pancake-sort": function () {
        function flip(end) { for (var l = 0; l < end; l++, end--) swap(l, end); }
        for (j = n - 1; j > 0; j--) {
          var top = 0;
          for (i = 1; i <= j; i++) { compare(top, i); if (a[i] > a[top]) top = i; }
          if (top !== j) { flip(top); flip(j); }
        }
      },
      "cycle-sort": function () {
        for (var s = 0; s < n - 1; s++) {
          var item = a[s], pos;
          do {
            pos = s;
            for (i = s + 1; i < n; i++) if (a[i] < item) pos++;
            if (pos === s && item === a[s]) break;
            while (item === a[pos]) pos++;
            var held = a[pos]; write(pos, item); item = held;
          } while (pos !== s);
        }
      },
      "counting-sort": function () {
        var count = [];
        a.forEach(function (v, i) { look(i); count[v] = (count[v] || 0) + 1; });
        k = 0;
        count.forEach(function (c, v) { while (c--) write(k++, v); });
      },
      "radix-sort": function () {
        var max = Math.max.apply(null, a);
        for (var d = 1; d <= max; d *= 10) {
          var buckets = [[], [], [], [], [], [], [], [], [], []];
          a.forEach(function (v) { buckets[Math.floor(v / d) % 10].push(v); });
          [].concat.apply([], buckets).forEach(function (v, i) { write(i, v); });
        }
      },
      "jump-search": function () {
        var step = Math.floor(Math.sqrt(n)), lo = 0;
        while (lo + step < n && look(lo + step - 1) < target) lo += step;
        for (i = lo; i < n && look(i) < target; i++);
      },
      "interpolation-search": function () {
        var lo = 0, hi = n - 1;
        while (lo <= hi && target >= a[lo] && target <= a[hi]) {
          var p = a[hi] === a[lo] ? lo : lo + Math.floor((target - a[lo]) * (hi - lo) / (a[hi] - a[lo]));
          if (look(p) === target) return;
          if (a[p] < target) lo = p + 1; else hi = p - 1;
        }
      },
      "exponential-search": function () {
        for (i = 1; i < n && look(i) < target; i *= 2);
        binary(i >> 1, Math.min(i, n - 1));
      },
      "ternary-search": function () {
        var lo = 0, hi = n - 1;
        while (lo <= hi) {
          var t = Math.floor((hi - lo) / 3), p = lo + t, q = hi - t;
          if (look(p) === target || look(q) === target) return;
          if (target < a[p]) hi = p - 1; else if (target > a[q]) lo = q + 1; else { lo = p + 1; hi = q - 1; }
        }
      },
      "reverse-array": function () { for (i = 0, j = n - 1; i < j; i++, j--) swap(i, j); },
      "two-sum-sorted": function () {
        a.sort(function (x, y) { return x - y; });
        var goal = a[2] + a[n - 4];
        for (i = 0, j = n - 1; i < j; ) {
          show([i, j], a[i] + " + " + a[j] + " = " + (a[i] + a[j]) + ", target " + goal);
          if (a[i] + a[j] === goal) return "Pair found";
          if (a[i] + a[j] < goal) i++; else j--;
        }
      },
      "sliding-window": function () {
        var sum = 0, best = 0;
        for (i = 0; i < n; i++) {
          sum += a[i] - (i >= 4 ? a[i - 4] : 0);
          if (i >= 3) { best = Math.max(best, sum); show([i - 3, i - 2, i - 1, i], "Window " + sum + ", best " + best); }
        }
        return "Best window sum is " + best;
      },
      "kadane": function () {
        // bars cannot be negative, so each value counts as (value - 50)
        var here = 0, best = -Infinity, start = 0;
        for (i = 0; i < n; i++) {
          if (here <= 0) { here = 0; start = i; }
          here += a[i] - 50; best = Math.max(best, here);
          show(Array.from({ length: i - start + 1 }, function (_, m) { return start + m; }), "Using value - 50: here " + here + ", best " + best);
        }
        return "Best subarray sum is " + best;
      },
      "dutch-flag": function () {
        var lo = 0, mid = 0, hi = n - 1;
        while (mid <= hi) {
          look(mid);
          if (a[mid] < 35) swap(lo++, mid++); else if (a[mid] > 65) swap(mid, hi--); else mid++;
        }
        return "Partitioned: below 35, 35 to 65, above 65";
      },
      "majority-vote": function () {
        // make one value the majority so there is something to find
        for (i = 0; i < n; i += 2) a[i] = a[0];
        a[1] = a[0];
        var who, votes = 0;
        a.forEach(function (v, i) {
          if (!votes) who = v;
          votes += v === who ? 1 : -1;
          show([i], "Candidate " + who + ", votes " + votes);
        });
        return "Majority value is " + who;
      },
      "shuffle": function () {
        for (i = n - 1; i > 0; i--) swap(i, Math.floor(Math.random() * (i + 1)));
        return "Shuffled";
      }
    };
    if (more[algo]) {
      var said = more[algo]();
      var hit = target === undefined ? -1 : a.indexOf(target);
      show(hit < 0 ? [] : [hit], said || (hit < 0 ? "Sorted" : "Found at position " + hit));
      return frames;
    }
    show([], target === undefined ? "Start" : "Find " + target);
    if (algo === "bubble-sort") {
      for (j = n - 1; j > 0; j--) for (i = 0; i < j; i++) { compare(i, i + 1); if (a[i] > a[i + 1]) swap(i, i + 1); }
    } else if (algo === "selection-sort") {
      for (i = 0; i < n; i++) {
        var low = i;
        for (j = i + 1; j < n; j++) { compare(low, j); if (a[j] < a[low]) low = j; }
        if (low !== i) swap(i, low);
      }
    } else if (algo === "insertion-sort") {
      for (i = 1; i < n; i++) for (j = i; j && a[j - 1] > a[j]; j--) swap(j - 1, j);
    } else if (algo === "merge-sort") {
      (function sort(lo, hi) {
        if (hi - lo < 2) return;
        var mid = (lo + hi) >> 1;
        sort(lo, mid); sort(mid, hi);
        var left = a.slice(lo, mid), right = a.slice(mid, hi), l = 0, r = 0;
        for (var k = lo; k < hi; k++) {
          a[k] = r >= right.length || (l < left.length && left[l] <= right[r]) ? left[l++] : right[r++];
          show([k], "Merge " + a[k] + " into position " + k);
        }
      })(0, n);
    } else if (algo === "quick-sort") {
      (function sort(lo, hi) {
        if (lo >= hi) return;
        var p = lo;
        for (var k = lo; k < hi; k++) { compare(k, hi); if (a[k] < a[hi]) swap(k, p++); }
        swap(p, hi);
        sort(lo, p - 1); sort(p + 1, hi);
      })(0, n - 1);
    } else if (algo === "linear-search") {
      for (i = 0; i < n; i++) { show([i], "Check " + a[i]); if (a[i] === target) break; }
    } else {
      var lo = 0, hi = n - 1;
      while (lo <= hi) {
        var mid = (lo + hi) >> 1;
        show([mid], "Range " + lo + " to " + hi + ", middle is " + a[mid]);
        if (a[mid] === target) break;
        if (a[mid] < target) lo = mid + 1; else hi = mid - 1;
      }
    }
    var search = target !== undefined, found = a.indexOf(target);
    show(search ? [found] : [], search ? "Found at position " + found : "Sorted");
    return frames;
  }

  function gridFrames(algo, walls) {
    var bfs = algo === "breadth-first-search", todo = [0], seen = {}, frames = [], count = 0;
    var queued = { 0: true }, goal = W * H - 1, dist = { 0: 0 };
    var best = /dijkstra|a-star|greedy/.test(algo);
    function left(c) { return Math.abs((c % W) - (goal % W)) + Math.abs(Math.floor(c / W) - Math.floor(goal / W)); }
    function rank(c) { return (algo === "greedy-best-first" ? 0 : dist[c]) + (algo === "dijkstra" ? 0 : left(c)); }
    while (todo.length) {
      if (best) todo.sort(function (p, q) { return rank(p) - rank(q); });
      var c = bfs || best ? todo.shift() : todo.pop();
      if (seen[c]) continue;
      seen[c] = true;
      frames.push({ seen: Object.assign({}, seen), at: c, msg: "Visit " + ++count });
      var x = c % W, near = [x < W - 1 ? c + 1 : -1, c + W, x > 0 ? c - 1 : -1, c - W];
      near.forEach(function (n) {
        if (n < 0 || n >= W * H || walls[n] || seen[n] || ((bfs || best) && queued[n])) return;
        dist[n] = dist[c] + 1;
        queued[n] = true;
        todo.push(n);
      });
      if (best && c === goal) { frames[frames.length - 1].msg = "Goal reached, path length " + dist[c]; break; }
    }
    return frames;
  }

  if (typeof module !== "undefined") module.exports = { arrayFrames: arrayFrames, gridFrames: gridFrames };
  if (!root.document) return;

  var box = document.getElementById("viz"), algo = box.dataset.algo;
  var stage = document.getElementById("viz-stage"), play = document.getElementById("viz-play");
  var isGrid = /first|dijkstra|a-star/.test(algo), frames, walls, at = 0, timer = null;

  function random(n) { return Math.floor(Math.random() * n); }

  function fresh() {
    stop();
    at = 0;
    if (isGrid) {
      walls = {};
      for (var w = 1; w < W * H; w++) if (w !== 1 && w !== W && random(5) === 0) walls[w] = true; // never box in the start
      frames = gridFrames(algo, walls);
    } else {
      var a = [], target;
      while (a.length < 14) { var v = 5 + random(95); if (a.indexOf(v) < 0) a.push(v); }
      if (/search/.test(algo)) {
        if (algo !== "linear-search") a.sort(function (p, q) { return p - q; });
        target = a[random(a.length)];
      }
      frames = arrayFrames(algo, a, target);
    }
    draw();
  }

  function cell(style, text) {
    var el = document.createElement("div");
    el.style.cssText = style;
    el.textContent = text;
    return el;
  }

  function draw() {
    var f = frames[at];
    stage.textContent = "";
    if (isGrid) {
      stage.style.cssText = "display:grid;gap:3px;grid-template-columns:repeat(" + W + ",1fr);max-width:36rem";
      for (var i = 0; i < W * H; i++) {
        var colour = walls[i] ? "var(--color-ink)" : i === f.at ? "var(--color-red)" : f.seen[i] ? "var(--color-ok)" : "var(--color-bg)";
        stage.appendChild(cell("aspect-ratio:1;border:1px solid var(--color-ink);background:" + colour, ""));
      }
    } else {
      stage.style.cssText = "display:flex;gap:4px;align-items:flex-end;height:16rem";
      f.a.forEach(function (v, i) {
        var colour = f.marks.indexOf(i) < 0 ? "var(--color-muted)" : "var(--color-red)";
        stage.appendChild(cell("flex:1;text-align:center;font:12px var(--font-mono);color:var(--color-bg);height:" + v + "%;background:" + colour, v));
      });
    }
    document.getElementById("viz-msg").textContent = f.msg + " (step " + (at + 1) + " of " + frames.length + ")";
  }

  function stop() { clearTimeout(timer); timer = null; play.textContent = "Play"; }
  function move(by) { at = Math.max(0, Math.min(frames.length - 1, at + by)); draw(); }
  function tick() {
    if (at >= frames.length - 1) return stop();
    move(1);
    timer = setTimeout(tick, 1000 / document.getElementById("viz-speed").value);
  }

  play.addEventListener("click", function () {
    if (timer) return stop();
    if (at >= frames.length - 1) at = 0;
    play.textContent = "Pause";
    tick();
  });
  document.getElementById("viz-next").addEventListener("click", function () { stop(); move(1); });
  document.getElementById("viz-back").addEventListener("click", function () { stop(); move(-1); });
  document.getElementById("viz-new").addEventListener("click", fresh);
  fresh();
})(this);
