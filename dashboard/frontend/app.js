/* ADO Backup Utility dashboard. Plain JavaScript, no dependencies. */
(function () {
  "use strict";

  var BRAND = "ADO Backup Utility";
  var main = document.getElementById("main");
  var live = document.getElementById("live");
  var view = 0;        // goes up on every page change, so late answers are ignored
  var fresh = false;   // true when Refresh was pressed

  // ---- helpers ----------------------------------------------------------

  // Text always goes in as text, so backup names can never run as code.
  function el(tag, attrs) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "onclick" || k === "oninput" || k === "onchange") node[k] = attrs[k];
      else if (attrs[k] != null && attrs[k] !== false) node.setAttribute(k, attrs[k]);
    });
    for (var i = 2; i < arguments.length; i++) add(node, arguments[i]);
    return node;
  }
  function add(node, child) {
    if (child == null || child === false) return;
    if (Array.isArray(child)) child.forEach(function (c) { add(node, c); });
    else node.append(child.nodeType ? child : String(child));
  }
  function put(node) {
    node.replaceChildren();
    for (var i = 1; i < arguments.length; i++) add(node, arguments[i]);
  }
  function num(n) { return Number(n || 0).toLocaleString(); }
  function plural(n, word) { return num(n) + " " + word + (n === 1 ? "" : "s"); }
  function size(n) {
    var u = ["B", "KB", "MB", "GB", "TB"], i = 0;
    while (n >= 1024 && i < 4) { n /= 1024; i++; }
    return (i && n < 10 ? n.toFixed(1) : Math.round(n)) + " " + u[i];
  }
  function took(s) {
    if (s == null) return "-";
    s = Math.round(s);
    if (s < 60) return s + "s";
    if (s < 3600) return Math.floor(s / 60) + "m " + (s % 60) + "s";
    return Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m";
  }
  function stampDate(t) {
    return new Date(t.replace(/^(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)Z$/, "$1-$2-$3T$4:$5:$6Z"));
  }
  // Every time on the page is local time.
  function date(d) {
    if (!(d instanceof Date)) d = new Date(d);
    return isNaN(d) ? "-" : d.toLocaleString(undefined,
      { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
  }
  function ago(hours) {
    if (hours == null) return "never";
    var n = hours < 48 ? Math.floor(hours) : Math.floor(hours / 24);
    return n < 1 ? "less than an hour ago" : plural(n, hours < 48 ? "hour" : "day") + " ago";
  }
  var LABEL = { healthy: "Healthy", warning: "Warning", failed: "Failed" };
  var SHAPE = { healthy: "M4.5 8.2l2.4 2.4 4.6-4.8", warning: "M8 4.2v4.6M8 11.6v.1", failed: "M5.4 5.4l5.2 5.2M10.6 5.4l-5.2 5.2", none: "M5 8h6" };
  var NS = "http://www.w3.org/2000/svg";
  function svg(tag, a) { var n = document.createElementNS(NS, tag); Object.keys(a).forEach(function (k) { n.setAttribute(k, a[k]); }); return n; }
  function pill(s, text) {
    var kind = SHAPE[s] ? s : "none", icon = svg("svg", { "class": "dot " + kind, viewBox: "0 0 16 16", "aria-hidden": "true" });
    icon.append(svg("circle", { cx: 8, cy: 8, r: 8 }), svg("path", { d: SHAPE[kind] }));
    return el("span", { "class": "status" }, icon, text || LABEL[s] || s);
  }
  function name(part) { try { return decodeURIComponent(part); } catch (e) { return part; } }
  // Where you are: the line at the top, and the marked page on the left.
  function place(page) {
    var crumbs = document.getElementById("crumbs");
    put(crumbs, Array.prototype.slice.call(arguments, 1));
    document.querySelectorAll("#side a").forEach(function (a) {
      if (a.getAttribute("href") === page) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
  }
  function runPath(r) { return [r.host, r.org, r.timestamp].map(encodeURIComponent).join("/"); }
  function runLink(r, text) { return el("a", { href: "#/run/" + runPath(r) }, text || date(stampDate(r.timestamp))); }
  function list(items) { return items && items.length ? el("ul", {}, items.map(function (t) { return el("li", {}, t); })) : null; }
  function table(heads, rows) {
    return el("div", { "class": "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, heads.map(function (h) {
        return el("th", { scope: "col", "class": h[0] === "#" ? "num" : null }, h.replace(/^#/, ""));
      }))),
      el("tbody", {}, rows.map(function (r) {
        return el("tr", {}, r.map(function (c, i) { return el("td", { "class": heads[i][0] === "#" ? "num" : null }, c); }));
      }))));
  }

  function api(path, params, options) {
    var q = new URLSearchParams();
    Object.keys(params || {}).forEach(function (k) { if (params[k] !== "" && params[k] != null) q.set(k, params[k]); });
    if (fresh) q.set("refresh", "1");
    // A lapsed sign-in must not be sent through a cross-site redirect.
    return fetch("/api/" + path + (q.toString() ? "?" + q : ""), Object.assign({ redirect: "manual" }, options)).then(function (r) {
      if (r.type === "opaqueredirect" || r.status === 401) throw new Error("Your sign-in has ended. Reload the page.");
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (!r.ok) throw new Error(data.error || "The server replied with error " + r.status);
        return data;
      });
    }, function () { throw new Error("Could not reach the dashboard server"); });
  }

  // Show loading, then the result, or a clear failure. Never an empty "all good".
  function load(box, what, promise, draw) {
    var mine = view;
    box.ask = (box.ask || 0) + 1;
    var ask = box.ask;
    put(box, el("p", { "class": "muted" }, "Loading…"));
    promise.then(function (data) { if (mine === view && ask === box.ask) draw(data); }).catch(function (e) {
      if (mine !== view || ask !== box.ask) return;
      put(box, el("div", { "class": "card problem", role: "alert" },
        el("strong", {}, "Couldn't load " + what), el("p", {}, e.message), el("button", { onclick: route }, "Try again")));
    });
  }

  // A search box, filters and pages over one API list.
  function pager(box, what, path, opts) {
    var p = { q: "", offset: 0, limit: 100 }, built = false, timer;
    var tools = el("div", { "class": "tools" }), body = el("div"), top = el("div");
    put(box, top, tools, body);
    function again(reset) {
      if (reset) p.offset = 0;
      load(body, what, api(path, p), function (d) {
        if (!built) { built = true; build(d); }
        if (p.offset && p.offset >= d.total) { p.offset = 0; return again(); }
        if (opts.top) put(top, opts.top(d));
        var end = Math.min(p.offset + p.limit, d.total);
        put(body, d.total ? opts.draw(d) : el("p", {}, p.q || p.category || p.status || p.org || p.level ? "Nothing matches." : opts.empty),
          d.total > p.limit && el("p", { "class": "tools" },
            el("button", { disabled: p.offset ? null : "", onclick: function () { p.offset -= p.limit; again(); } }, "Previous"),
            el("span", {}, num(p.offset + 1) + "–" + num(end) + " of " + num(d.total)),
            el("button", { disabled: end < d.total ? null : "", onclick: function () { p.offset += p.limit; again(); } }, "Next")));
        live.textContent = plural(d.total, "result");
      });
    }
    function build(d) {
      if (opts.search) tools.append(el("input", { type: "search", placeholder: "Search", "aria-label": "Search " + what,
        oninput: function () { p.q = this.value; clearTimeout(timer); timer = setTimeout(again, 250, true); } }));
      (opts.filters || []).forEach(function (f) {
        var values = f.values || d[f.from] || [];
        if (values.length < 2) return;
        tools.append(el("select", { "aria-label": f.label, onchange: function () { p[f.key] = this.value; again(true); } },
          el("option", { value: "" }, f.label), values.map(function (v) { return el("option", { value: v }, f.names ? f.names[v] : v); })));
      });
    }
    if (opts.limit) p.limit = opts.limit;
    again();
  }

  // ---- home -------------------------------------------------------------

  function chart(runs) {
    var tip = el("p", { id: "tip", "class": "muted" }, "Point at a bar to see details.");
    var W = 1000, H = 130, most = Math.max.apply(null, runs.map(function (r) { return r.items; })) || 1;
    var step = W / runs.length, root = svg("svg", { "class": "chart", viewBox: "0 0 " + W + " " + (H + 4), preserveAspectRatio: "xMinYMid meet", role: "group", "aria-label": "Items saved in each backup, oldest first" });
    root.append(svg("line", { x1: 0, x2: W, y1: H, y2: H }));
    runs.forEach(function (r, i) {
      var h = r.items ? Math.max(3, r.items / most * (H - 8)) : 0, w = Math.min(24, step - 2), x = i * step + (step - w) / 2, c = Math.min(2, h, w / 2);
      var text = date(stampDate(r.timestamp)) + ": " + plural(r.items, "item") + ", " + plural(r.errors, "error") + ", " + LABEL[r.health.status];
      var a = svg("a", { href: "#/run/" + runPath(r), "aria-label": text });
      a.append(svg("rect", { "class": "hit", x: i * step, y: 0, width: step, height: H }));
      a.append(svg("path", { "class": "bar", d: "M" + x + " " + H + "v" + (c - h) + "q0 " + -c + " " + c + " " + -c + "h" + (w - 2 * c) + "q" + c + " 0 " + c + " " + c + "v" + (h - c) + "z" }));
      a.addEventListener("mouseenter", function () { tip.textContent = text; });
      a.addEventListener("focus", function () { tip.textContent = text; });
      root.append(a);
    });
    return el("div", { "class": "card" }, root, tip);
  }

  function home() {
    document.title = BRAND;
    place("#/", el("span", {}, "Overview"));
    var over = el("div"), hist = el("div"), trend = el("div");
    put(main, over, trend, hist);
    load(over, "the backup status", api("overview"), function (d) {
      checked(d);
      var orgs = d.organisations, bad = orgs.filter(function (o) { return o.status === "failed"; }).length;
      var warn = orgs.filter(function (o) { return o.status === "warning"; }).length;
      var title = !orgs.length ? "No backups found" : bad ? "Your backups need fixing" : warn ? "Your backups need a look" : "Your backups are healthy";
      put(over, el("h1", {}, title),
        !orgs.length && el("p", {}, "Nothing was found in storage. Check the container name and that uploads are working."),
        orgs.map(orgCard), !d.alerts.length || d.alert_problems.length ? alertCard(d) : null);
      load(hist, "recent backups", api("backups", { limit: 5 }), function (b) {
        put(hist, b.total > 0 && [el("h2", {}, "Recent backups"), runTable(b.rows), el("a", { href: "#/backups" }, "View all backups")]);
      });
      if (orgs.length === 1) load(trend, "the trend", api("backups", { limit: 30 }), function (b) {
        put(trend, b.rows.length > 1 && [el("h2", {}, "Items saved in each backup"), chart(b.rows.slice().reverse())]);
      });
    });
  }
  function checked(d) { document.getElementById("updated").textContent = "Checked " + date(d.generated_at); }
  function runTable(rows) {
    return table(["Status", "Backup", "Organisation", "#Items", "#Errors", "#Size", "#Time taken"], rows.map(function (r) {
      return [pill(r.health.status), runLink(r), r.org, num(r.items), num(r.errors), size(r.data_bytes), took(r.duration_seconds)];
    }));
  }
  function backups() {
    document.title = "Backups - " + BRAND;
    place("#/backups", el("span", {}, "Backups"));
    var hist = el("div");
    put(main, el("h1", {}, "Backups"), hist);
    load(hist, "the backup history", api("overview"), function (d) {
      checked(d);
      pager(hist, "the backup history", "backups", {
        limit: 25, empty: "No backups yet.",
        filters: [{ key: "status", label: "Any status", values: ["healthy", "warning", "failed"] },
          { key: "org", label: "All organisations", values: d.organisations.map(function (o) { return o.host + "/" + o.org; }) }],
        draw: function (b) { return runTable(b.rows); }
      });
    });
  }
  function alerts() {
    document.title = "Alerts - " + BRAND;
    place("#/alerts", el("span", {}, "Alerts"));
    var box = el("div");
    put(main, el("h1", {}, "Alerts"), box);
    load(box, "the alert settings", api("overview"), function (d) { checked(d); put(box, alertCard(d)); });
  }
  function orgCard(o) {
    return el("section", { "class": "card" },
      el("div", { "class": "head" }, el("h2", {}, o.org), pill(o.status)),
      list(o.reasons) || el("p", {}, "Nothing to fix."),
      el("p", {}, "Latest: ", runLink(o.latest),
        o.last_good && o.last_good.timestamp !== o.latest.timestamp && [". Last usable: ", runLink(o.last_good)],
        o.last_good && " (" + ago(o.age_hours) + ")"),
      list(o.latest.health.notes));
  }
  function alertCard(d) {
    var out = el("div", { role: "status" });
    var names = d.alerts.map(function (a) { return { email: "email", teams: "Teams", webhook: "webhook" }[a]; });
    return el("section", { "class": "card" }, el("h3", {}, names.length ? "Alerts are on" : "Alerts are off"),
      el("p", {}, names.length ? "Sent by " + names.join(", ") + "." : "Nobody will be told if a backup fails."),
      list(d.alert_problems),
      names.length > 0 && el("button", { "class": "primary", onclick: function () {
        var b = this; b.disabled = true; put(out, "Sending…");
        api("alerts/test", {}, { method: "POST", headers: { "X-Requested-With": "ado-backup-dashboard" } }).then(function (r) {
          put(out, list(Object.keys(r.results).map(function (c) { return c + ": " + (r.results[c] || "sent"); })));
        }).catch(function (e) { put(out, e.message); }).then(function () { b.disabled = false; });
      } }, "Send a test alert"), out);
  }

  // ---- one backup -------------------------------------------------------

  var TABS = [["", "Summary"], ["errors", "Errors"], ["log", "Log"], ["changes", "Changes"], ["inventory", "Saved items"], ["verification", "Checks"]];

  function run(path, tab) {
    var head = el("div"), body = el("div");
    place("#/backups", el("a", { href: "#/backups" }, "Backups"), el("span", {}, name(path.split("/")[1])));
    put(main, head);
    load(head, "this backup", api("backups/" + path), function (r) {
      document.title = r.org + " " + date(stampDate(r.timestamp)) + " - " + BRAND;
      put(head, el("h1", {}, date(stampDate(r.timestamp)), " ", pill(r.health.status)),
        el("p", { "class": "muted" }, r.org + " · " + r.host + " · " + r.timestamp),
        el("nav", { "class": "tabs", "aria-label": "Backup details" }, TABS.map(function (t) {
          return el("a", { href: "#/run/" + path + (t[0] ? "/" + t[0] : ""), "aria-current": t[0] === tab ? "page" : null },
            t[1], t[0] === "errors" && r.errors > 0 && el("span", { "class": "count" }, num(r.errors)));
        })), body);
      if (!tab) summary(body, r);
      else if (!r.manifest && tab !== "log" && tab !== "errors") put(body, el("p", {}, "This backup has no readable summary, so there are no details to show."));
      else ({ errors: errors, log: log, changes: changes, inventory: inventory, verification: checks })[tab](body, path);
    });
  }

  function summary(box, r) {
    var m = r.manifest || {}, v = r.verification && r.verification.summary;
    function tile(k, val) { return el("div", { "class": "tile" }, el("span", {}, k), el("b", {}, val)); }
    put(box, el("div", { "class": "card" },
        list(r.health.reasons) || el("p", {}, "Nothing to fix."), list(r.health.notes)),
      el("div", { "class": "tiles" }, tile("Items saved", num(r.items)), tile("Errors", num(r.errors)),
        tile("Backup size", r.data_files ? size(r.data_bytes) : "No files"), tile("Time taken", took(r.duration_seconds)),
        tile("Checks passed", v ? num(v.passed) + " of " + num((v.passed || 0) + (v.failed || 0) + (v.errors || 0) + (v.skipped || 0)) : "Not checked")),
      projects(m));
  }
  function projects(m) {
    var rows = m.summary;
    if (!rows) return el("p", { "class": "muted" }, "This older backup has no details for each project.");
    var groups = {};
    (m.projects || []).forEach(function (p) { groups[" " + p] = []; });
    rows.forEach(function (r) { (groups[" " + r.project] = groups[" " + r.project] || []).push(r); });
    return [el("h2", {}, "Each project"), Object.keys(groups).sort().map(function (key) {
      var g = groups[key], errs = g.reduce(function (a, r) { return a + r.errors; }, 0);
      var gone = key !== " " && !g.some(function (r) { return r.items; });
      return el("details", { "class": "card", open: errs || gone ? "" : null },
        el("summary", {}, el("strong", {}, key === " " ? "Whole organisation" : key.slice(1)), " ",
          pill(errs || gone ? "warning" : "healthy", gone ? "nothing saved" : errs ? plural(errs, "error") : "no errors")),
        g.length > 0 && table(["Data", "Result", "#Saved", "#Errors"], g.map(function (r) {
          return [r.category.replace(/_/g, " "), r.errors ? (r.items ? pill("warning", "Partly saved") : pill("failed", "Not saved")) : pill("healthy", "Saved"), num(r.items), num(r.errors)];
        })));
    })];
  }

  function errors(box, path) {
    pager(box, "errors", "backups/" + path + "/errors", {
      search: true, empty: "No errors recorded.", filters: [{ key: "category", label: "All data", from: "categories" }],
      top: function (d) {
        return d.groups.length > 0 && [el("h2", {}, "What went wrong"), d.groups.slice(0, 20).map(function (g) {
          return el("div", { "class": "card" }, el("strong", {}, plural(g.count, "time") + " in " + g.category.replace(/_/g, " ")),
            el("p", {}, g.example.slice(0, 400)), g.hint && el("p", {}, el("strong", {}, "Try this: "), g.hint),
            el("p", { "class": "muted" }, "For example: " + g.names.join(", ")));
        }), el("h2", {}, "Every error")];
      },
      draw: function (d) {
        return table(["Data", "Name", "Error", "Time"], d.rows.map(function (e) { return [e.category, e.name, e.error, date(e.timestamp)]; }));
      }
    });
  }
  var LEVELS = { DEBUG: "Detail", INFO: "Info", WARNING: "Warning", ERROR: "Error", CRITICAL: "Error" };
  function log(box, path) {
    pager(box, "the log", "backups/" + path + "/log", {
      search: true, limit: 200, empty: "This backup has no saved log. Backups made before this feature was added do not have one.",
      filters: [{ key: "level", label: "Everything", values: ["INFO", "WARNING", "ERROR"],
        names: { INFO: "Hide detail", WARNING: "Warnings and errors", ERROR: "Errors only" } }],
      top: function (d) {
        return d.exists && el("p", { "class": "tools" },
          el("span", { "class": "muted" }, d.cut ? "This log is very long, so only the newest part is shown. The full log is in the backup." : "Oldest first. Known secrets are removed."),
          el("a", { href: "/api/backups/" + path + "/log?download=1", download: "" }, "Download log"));
      },
      draw: function (d) {
        return el("div", { "class": "log", role: "log", "aria-live": "off", tabindex: "0" }, d.rows.map(function (r) {
          var t = r.timestamp ? new Date(r.timestamp) : null;
          return el("div", { "class": "line " + String(r.level).toLowerCase() },
            el("time", { title: r.timestamp }, t && !isNaN(t) ? t.toLocaleTimeString(undefined, { hour12: false }) : ""),
            el("b", {}, LEVELS[r.level] || r.level), el("span", {}, r.source ? r.source + ": " : "", r.message));
        }));
      }
    });
  }
  function inventory(box, path) {
    pager(box, "saved items", "backups/" + path + "/inventory", {
      search: true, empty: "Nothing was saved.", filters: [{ key: "category", label: "All data", from: "categories" }],
      draw: function (d) {
        return table(["Data", "Name", "#Count", "Fingerprint", "Time"], d.rows.map(function (e) {
          return [e.category, e.name, e.count == null ? "" : num(e.count),
            e.sha256 ? el("code", { title: e.sha256 }, e.sha256.slice(0, 12)) : "", date(e.timestamp)];
        }));
      }
    });
  }
  function checks(box, path) {
    pager(box, "checks", "backups/" + path + "/verification", {
      search: true, empty: "This backup was not checked. Add --verify to the backup command.",
      filters: [{ key: "status", label: "Any result", values: ["pass", "fail", "error", "skip"] }],
      top: function (d) {
        var s = d.summary;
        return s && el("p", {}, plural(s.passed || 0, "check") + " passed, " + num(s.failed) + " failed, " +
          num(s.errors) + " could not run, " + num(s.skipped) + " skipped.");
      },
      draw: function (d) {
        return table(["Result", "Project", "Data", "Item", "Note"], d.rows.map(function (r) {
          var kind = { pass: "healthy", fail: "failed", error: "warning" }[r.status] || "none";
          return [pill(kind, { pass: "Passed", fail: "Failed", error: "Could not run", skip: "Skipped" }[r.status] || r.status), r.project, r.category, r.item, r.note];
        }));
      }
    });
  }
  function changes(box, path) {
    load(box, "changes", api("backups/" + path + "/changes"), function (d) {
      if (!d.previous) return put(box, el("p", {}, "This is the first backup, so there is nothing to compare."));
      put(box, el("p", {}, "Compared with ", runLink(d.previous)), [
        ["removed", "No longer saved"], ["new_errors", "New errors"], ["fixed_errors", "Errors now fixed"], ["added", "New items"]
      ].map(function (k) {
        var c = d[k[0]];
        return el("details", { "class": "card", open: c.total && k[0] !== "added" && k[0] !== "fixed_errors" ? "" : null },
          el("summary", {}, k[1] + ": " + num(c.total)), list(c.names),
          c.total > c.names.length && el("p", { "class": "muted" }, "Showing the first " + num(c.names.length) + "."));
      }));
    });
  }

  // ---- addresses --------------------------------------------------------

  // The page address can be typed by anyone, so it must not lead to another request.
  function backupPath(parts) {
    var names = parts.map(name);
    if (names.length !== 3 || !/^\d{8}T\d{6}Z$/.test(names[2])) return "";
    if (names.slice(0, 2).some(function (n) { return !/^[\p{L}\p{N}_.-]+$/u.test(n) || n === "." || n.includes(".."); })) return "";
    return names.map(encodeURIComponent).join("/");
  }

  function route() {
    view++;
    var parts = location.hash.replace(/^#\/?/, "").split("/");
    var path = parts[0] === "run" && backupPath(parts.slice(1, 4));
    if (parts[0] === "run" && !path) {
      place("#/backups", el("a", { href: "#/backups" }, "Backups"));
      put(main, el("h1", {}, "Backup not found"), el("p", {}, "This address is not a backup. Choose one from the list."));
    } else if (path) {
      var tab = parts[4] || "";
      run(path, TABS.some(function (t) { return t[0] === tab; }) ? tab : "");
    } else if (parts[0] === "backups") backups();
    else if (parts[0] === "alerts") alerts();
    else home();
  }
  window.addEventListener("hashchange", function () { fresh = false; route(); main.focus({ preventScroll: true }); window.scrollTo(0, 0); });
  document.getElementById("refresh").addEventListener("click", function () { fresh = true; route(); fresh = false; });
  route();
})();
