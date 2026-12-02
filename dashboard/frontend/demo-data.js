/* Made-up answers for demo.html. */
(function () {
  "use strict";
  function iso(days) { return new Date(Date.now() - days * 864e5).toISOString(); }
  function stamp(days) { return iso(days).replace(/[-:]|\.\d+/g, ""); }
  function run(i) {
    var errors = i === 1 ? 37 : 0, drop = i === 3;
    return { host: "dev.azure.com", org: "contoso", timestamp: stamp(1 + i * 7), items: drop ? 900 : 3850 - i * 30, errors: errors,
      duration_seconds: 5300 - i * 90, data_files: drop ? 0 : 1, data_bytes: drop ? 0 : 7.4e8 - i * 6e6,
      health: { status: drop ? "failed" : errors ? "warning" : "healthy", notes: [],
        reasons: drop ? ["The backup files were not uploaded", "75% smaller than usual (900 items, usually about 3,700)"] : errors ? ["37 items could not be saved"] : [] } };
  }
  var runs = []; for (var i = 0; i < 14; i++) runs.push(run(i));
  var data = ["projects", "git", "boards", "pipelines", "wikis"];
  // Same wording as the tool writes.
  function demoLog(it, q) {
    var t = Date.parse(iso(1)), rank = { DEBUG: 1, INFO: 2, WARNING: 3, ERROR: 4 }, rows = [];
    function say(level, source, message) { rows.push({ timestamp: new Date(t += 900).toISOString(), level: level, source: source, message: message }); }
    say("INFO", "orchestrator", "Backup started at " + it.timestamp);
    say("INFO", "orchestrator", "Organisation: https://dev.azure.com/contoso");
    ["Phoenix", "Platform"].forEach(function (p) {
      say("INFO", "orchestrator", "Processing project '" + p + "' …");
      data.forEach(function (c) {
        say("INFO", "orchestrator", "Started " + c + " for '" + p + "'");
        say("DEBUG", "azcli", "Running: az devops invoke --area " + c + " --resource list --http-method GET --output json --route-parameters project=" + p);
        say("DEBUG", "azcli", "az finished in 0.8s, exit code " + (it.errors && c === "pipelines" && p === "Phoenix" ? 1 : 0));
        if (it.errors && c === "pipelines" && p === "Phoenix") say("WARNING", "export", "pipelines failed for 'Phoenix/log/0': 403 access denied");
        say("DEBUG", "inventory", "Saved " + c + ": " + p + "/item/0 (1)");
        say("INFO", "orchestrator", "Finished " + c + " for '" + p + "' in 4.2s");
      });
    });
    say("INFO", "orchestrator", "Backup complete: " + it.items + " entities, " + it.errors + " errors");
    var text = (q.get("q") || "").toLowerCase(), least = rank[q.get("level")] || 0, off = +q.get("offset");
    rows = rows.filter(function (r) { return rank[r.level] >= least && (r.source + " " + r.message).toLowerCase().includes(text); });
    return { exists: true, cut: false, total: rows.length, rows: rows.slice(off, off + 200) };
  }
  function answer(path, q) {
    if (path === "/api/overview") return { generated_at: iso(0), max_age_hours: 192, alerts: ["email", "teams", "webhook"], alert_problems: [],
      organisations: [{ host: "dev.azure.com", org: "contoso", status: "healthy", reasons: [], overdue: false, age_hours: 24, latest: runs[0], last_good: runs[0] }] };
    if (path === "/api/alerts/test") return { results: { email: "", teams: "", webhook: "" } };
    if (path === "/api/backups") {
      var r = runs.filter(function (x) { return !q.get("status") || x.health.status === q.get("status"); }), o = +q.get("offset");
      return { total: r.length, rows: r.slice(o, o + +(q.get("limit") || 50)) };
    }
    var bits = path.split("/"), n = runs.findIndex(function (x) { return x.timestamp === bits[5]; }), it = runs[n];
    if (!it) return null;
    if (!bits[6]) return Object.assign({}, it, { previous: runs[n + 1] || null, verification: { summary: { passed: 24, failed: 0, skipped: 2, errors: 0 } },
      manifest: { projects: ["Phoenix", "Platform"], summary: ["Phoenix", "Platform"].flatMap(function (p) {
        return data.map(function (c) { return { project: p, category: c, items: 120, errors: p === "Phoenix" && c === "pipelines" ? it.errors : 0 }; }); }) } });
    var rows = [], text = (q.get("q") || "").toLowerCase();
    if (bits[6] === "errors") for (var e = 0; e < it.errors; e++) rows.push({ category: "pipelines", name: "Phoenix/log/" + e, error: "403 access denied", timestamp: it.timestamp && iso(1) });
    if (bits[6] === "inventory") for (var k = 0; k < it.items; k++) rows.push({ category: data[k % 5], name: "Phoenix/item/" + k, count: 1, sha256: "0123456789abcdef", timestamp: iso(1) });
    if (bits[6] === "verification") rows = data.map(function (c) { return { status: "pass", category: c, project: "Phoenix", item: "sample", note: "" }; });
    if (bits[6] === "changes") { var none = { total: 0, names: [] }; return runs[n + 1] ? { previous: runs[n + 1], added: { total: 1, names: ["boards: Phoenix/item/3849"] }, removed: none, new_errors: none, fixed_errors: none } : { previous: null }; }
    if (bits[6] === "log") return demoLog(it, q);
    var groups = rows.length && bits[6] === "errors" ? [{ category: "pipelines", example: "403 access denied", hint: "Give the backup account read access, or renew its token", count: rows.length, names: ["Phoenix/log/0"] }] : [];
    rows = rows.filter(function (x) { return (!q.get("category") || x.category === q.get("category")) && (!q.get("status") || x.status === q.get("status")) && JSON.stringify(x).toLowerCase().includes(text); });
    var off = +q.get("offset");
    return { exists: true, total: rows.length, rows: rows.slice(off, off + 100), categories: data, groups: groups, summary: { passed: 24, failed: 0, skipped: 2, errors: 0 } };
  }
  window.fetch = function (url) {
    var u = new URL(url, "http://demo"), body = answer(u.pathname, u.searchParams);
    return Promise.resolve(new Response(JSON.stringify(body || { error: "Backup not found" }), { status: body ? 200 : 404 }));
  };
})();
