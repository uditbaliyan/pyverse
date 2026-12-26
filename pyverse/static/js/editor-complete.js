/* Autocomplete for every CodeMirror editor: suggests as you type, or Ctrl+Space. */
(function () {
  "use strict";
  var WORDS = {
    python: ("and as assert break class continue def del elif else except finally for from global if import in is lambda " +
      "nonlocal not or pass raise return try while with yield True False None abs all any bin bool chr dict divmod " +
      "enumerate filter float format frozenset hash hex int isinstance iter len list map max min next ord pow print " +
      "range repr reversed round set slice sorted str sum super tuple type zip collections defaultdict Counter deque " +
      "heapq heappush heappop heapify bisect bisect_left itertools functools lru_cache append extend items keys values " +
      "join split strip lower upper startswith endswith").split(" "),
    sql: ("SELECT FROM WHERE GROUP BY ORDER HAVING LIMIT OFFSET DISTINCT JOIN LEFT INNER CROSS ON AS AND OR NOT NULL IS IN " +
      "BETWEEN LIKE EXISTS UNION ALL INSERT INTO VALUES UPDATE SET DELETE WITH RECURSIVE CASE WHEN THEN ELSE END COUNT " +
      "SUM AVG MIN MAX OVER PARTITION RANK DENSE_RANK ROW_NUMBER COALESCE ROUND LENGTH SUBSTR REPLACE DATE DATETIME " +
      "STRFTIME JULIANDAY ASC DESC").split(" ")
  };

  window.PyverseComplete = function (editor, extra) {
    var CM = window.CodeMirror;
    if (!CM || !CM.showHint) return;
    function hint(cm) {
      var cursor = cm.getCursor();
      var before = cm.getLine(cursor.line).slice(0, cursor.ch);
      var typed = (before.match(/[A-Za-z_]\w*$/) || [""])[0];
      var lower = typed.toLowerCase();
      var language = String(cm.getOption("mode")).indexOf("sql") >= 0 ? "sql" : "python";
      var all = WORDS[language].concat(extra || [], cm.getValue().match(/[A-Za-z_]\w{2,}/g) || []);
      var list = all.filter(function (word, i) {
        return word !== typed && word.toLowerCase().indexOf(lower) === 0 && all.indexOf(word) === i;
      }).slice(0, 12);
      return { list: list, from: CM.Pos(cursor.line, cursor.ch - typed.length), to: cursor };
    }
    function show(cm) { cm.showHint({ hint: hint, completeSingle: false }); }
    editor.addKeyMap({ "Ctrl-Space": show });
    editor.on("inputRead", function (cm, change) {
      var token = cm.getTokenAt(cm.getCursor()).type || "";
      if (/comment|string/.test(token) || !/^\w$/.test(change.text[0])) return;
      var cursor = cm.getCursor();
      if (/[A-Za-z_]\w$/.test(cm.getLine(cursor.line).slice(0, cursor.ch))) show(cm);
    });
  };
})();
