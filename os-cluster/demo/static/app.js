(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var unlocked = false;
  var lastPayload = 0;
  var selected = 100;
  var dots = [];
  var dotLayer = document.getElementById("dots");

  function $(id) { return document.getElementById(id); }

  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem("os_cluster_theme", theme); } catch (e) {}
    var btn = $("theme-btn");
    if (btn) btn.textContent = theme === "light" ? "Gelap" : "Terang";
  }
  function initTheme() {
    var saved = null;
    try { saved = localStorage.getItem("os_cluster_theme"); } catch (e) {}
    if (!saved) {
      saved = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
    }
    setTheme(saved);
    var btn = $("theme-btn");
    if (btn) {
      btn.addEventListener("click", function () {
        var current = document.documentElement.getAttribute("data-theme") || "dark";
        setTheme(current === "light" ? "dark" : "light");
      });
    }
  }
  initTheme();

  function fmt(value) {
    return Number(value || 0).toLocaleString("id-ID");
  }

  function mb(bytes) {
    var value = (bytes || 0) / 1048576;
    return value < 10 ? value.toFixed(1).replace(".", ",") : String(Math.round(value));
  }

  function toast(text, kind) {
    var box = $("toasts");
    while (box.children.length >= 3) {
      box.removeChild(box.firstChild);
    }
    var el = document.createElement("div");
    el.className = "toast " + (kind || "");
    el.textContent = text;
    box.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 4000);
  }

  function setLive(mode, text) {
    var el = $("live");
    el.className = "state " + mode;
    el.textContent = text;
  }

  function banner(text) {
    var el = $("banner");
    if (!text) {
      el.className = "banner";
      el.textContent = "";
      return;
    }
    el.className = "banner show";
    el.textContent = text;
  }

  // ---------------------------------------------------------- nodes
  var nodeRefs = [];

  function buildNodes() {
    var host = $("nodes");
    host.innerHTML = "";
    nodeRefs = [];
    for (var i = 1; i <= 3; i++) {
      var card = document.createElement("div");
      card.className = "node";

      var title = document.createElement("h3");
      title.textContent = "Server " + i;
      var badge = document.createElement("span");
      badge.className = "badge";
      badge.textContent = "-";
      title.appendChild(badge);

      var req = document.createElement("div");
      req.className = "req";
      req.textContent = "0 request";

      var meter = document.createElement("div");
      meter.className = "meter";
      meter.innerHTML =
        '<div class="row"><span class="cpu-label">CPU</span><span class="cpu-val">-</span></div>' +
        '<div class="track"><i class="cpu-bar"></i></div>' +
        '<div class="row"><span>RAM</span><span class="ram-val">-</span></div>' +
        '<div class="track ram"><i class="ram-bar"></i></div>';

      var until = document.createElement("div");
      until.className = "until";

      var actionBox = document.createElement("div");
      actionBox.className = "actions";
      var button = document.createElement("button");
      button.type = "button";
      button.className = "btn danger small";
      button.textContent = "Matikan";
      button.addEventListener("click", function (number) {
        return function () { pause(number); };
      }(i));
      actionBox.appendChild(button);

      card.appendChild(title);
      card.appendChild(req);
      card.appendChild(meter);
      card.appendChild(until);
      card.appendChild(actionBox);
      host.appendChild(card);

      nodeRefs.push({
        card: card,
        badge: badge,
        req: req,
        cpuLabel: meter.querySelector(".cpu-label"),
        cpuVal: meter.querySelector(".cpu-val"),
        cpuBar: meter.querySelector(".cpu-bar"),
        ramVal: meter.querySelector(".ram-val"),
        ramBar: meter.querySelector(".ram-bar"),
        until: until,
        button: button
      });
    }
  }

  function renderNodes(payload) {
    var nodes = (payload.cluster && payload.cluster.nodes) || [];
    var paused = payload.paused || {};
    for (var i = 0; i < nodeRefs.length; i++) {
      var node = nodes[i];
      var ref = nodeRefs[i];
      if (!node) {
        ref.card.className = "node";
        ref.badge.textContent = "TIDAK ADA";
        continue;
      }
      var up = node.status === "UP";
      var down = node.status === "DOWN";
      ref.card.className = "node " + (up ? "up" : down ? "down" : "queued");
      ref.badge.textContent = up ? "HIDUP" : down ? "MATI" : "TERTUNDA";
      var share = node.share ? "  porsi " + Math.round(node.share) + "%" : "";
      ref.req.textContent = fmt(node.requests) + " request" + (up ? share : ", dialihkan");

      var quota = Math.max((node.cores || 0.5) * 100, 0.1);
      var cpuPct = Math.min(100, ((node.cpu || 0) / quota) * 100);
      ref.cpuBar.style.width = cpuPct.toFixed(1) + "%";
      ref.cpuLabel.textContent = "CPU " + Math.round(node.cpu || 0) + "%";
      ref.cpuVal.textContent = node.cores ? "batas " + node.cores + " core" : "-";

      var ramPct = node.memLimit ? Math.min(100, ((node.mem || 0) / node.memLimit) * 100) : 0;
      ref.ramBar.style.width = ramPct.toFixed(1) + "%";
      ref.ramVal.textContent = node.memLimit
        ? mb(node.mem) + " / " + mb(node.memLimit) + " MB"
        : "-";

      var remaining = paused[String(i + 1)];
      if (remaining) {
        ref.until.className = "until show";
        ref.until.textContent = "Hidup lagi sendiri dalam " + remaining + " detik";
      } else {
        ref.until.className = "until";
        ref.until.textContent = "";
      }

      ref.button.hidden = !(unlocked && up);
      ref.button.disabled = !!remaining;
      ref.button.textContent = remaining ? "Menunggu pulih" : "Matikan";
    }
  }

  // ---------------------------------------------------------- job
  function renderJob(job, queue) {
    var wrap = $("progressWrap");
    if (!job) {
      wrap.className = "progress-wrap";
      if (queue > 0) toast(queue + " job menunggu antrean", "warn");
      return;
    }
    wrap.className = "progress-wrap show";
    var count = job.count || 0;
    var sent = job.sent || 0;
    var pct = count ? Math.min(100, (sent / count) * 100) : 0;
    $("pCount").textContent = fmt(sent) + " / " + fmt(count);
    $("pFill").style.width = pct.toFixed(1) + "%";
    $("pBar").className = "bar" + (job.fail > 0 ? " fail" : "");

    var stateText = {
      queued: "menunggu antrean",
      running: "berjalan",
      done: "selesai",
      canceled: "dihentikan",
      timeout: "melewati batas",
      failed: "gagal"
    }[job.state] || job.state;
    $("pState").textContent = stateText;
    $("pMeta").textContent = "p95 " + (job.p95 || 0) + " ms";

    var parts = [];
    parts.push(fmt(job.ok) + " sukses");
    if (job.fail > 0) {
      var failSub = [];
      if (job.fail_5xx > 0) failSub.push(fmt(job.fail_5xx) + " server 5xx");
      if (job.fail_timeout > 0) failSub.push(fmt(job.fail_timeout) + " timeout klien");
      var failText = fmt(job.fail) + " gagal";
      if (failSub.length) failText += " (" + failSub.join(", ") + ")";
      parts.push(failText);
    } else {
      parts.push("0 gagal");
    }
    if (job.elapsed) parts.push(job.elapsed + " detik");
    if (job.rate) parts.push(fmt(job.rate) + " req/s");
    if (job.reason) parts.push(job.reason);
    $("pNote").textContent = parts.join(", ");

    $("send").disabled = job.state === "running" || job.state === "queued";
  }

  // ---------------------------------------------------------- main render
  function render(payload) {
    lastPayload = Date.now();
    var cluster = payload.cluster || {};
    var totals = cluster.totals || {};
    $("total").textContent = fmt(totals.requests);
    $("rps").textContent = fmt(Math.round(totals.rps || 0));
    var err = $("errors");
    err.textContent = fmt(totals.errors);
    err.style.color = totals.errors > 0 ? "var(--down)" : "var(--up)";
    var nodes = cluster.nodes || [];
    var alive = 0;
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].status === "UP") alive++;
    }
    $("alive").innerHTML = alive + "<small>dari 3</small>";

    var when = new Date();
    $("clock").textContent = [when.getHours(), when.getMinutes(), when.getSeconds()]
      .map(function (v) { return String(v).padStart(2, "0"); }).join(":");

    if (cluster.age > 8) {
      setLive("late", "tertunda " + Math.round(cluster.age) + " detik");
      banner("Data kluster tidak diperbarui. Periksa HAProxy dan dashboard.");
    } else {
      setLive("on", "langsung");
      banner("");
    }

    renderNodes(payload);
    renderJob(payload.job, payload.queue);
    if (!reduceMotion) spawn(payload);
  }

  // ---------------------------------------------------------- dots
  function spawn(payload) {
    var rps = (payload.cluster && payload.cluster.totals && payload.cluster.totals.rps) || 0;
    if (rps < 0.5) return;
    var nodes = (payload.cluster && payload.cluster.nodes) || [];
    var up = [];
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].status === "UP") up.push({ index: i, weight: Math.max(nodes[i].rps || 1, 1) });
    }
    if (!up.length) return;
    var total = up.reduce(function (a, b) { return a + b.weight; }, 0);
    var count = Math.max(1, Math.min(4, Math.round(rps / 20)));
    var now = performance.now();
    for (var k = 0; k < count; k++) {
      var pick = Math.random() * total;
      var target = up[0].index;
      for (var j = 0; j < up.length; j++) {
        pick -= up[j].weight;
        if (pick <= 0) { target = up[j].index; break; }
      }
      var el = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      el.setAttribute("r", "4");
      el.setAttribute("fill", "var(--accent)");
      el.setAttribute("cx", "110");
      el.setAttribute("cy", "90");
      dotLayer.appendChild(el);
      dots.push({ el: el, lane: target, t0: now + k * 80, dur: 1000 });
    }
  }

  var LANE_Y = [40, 90, 140];
  function animate(now) {
    for (var i = dots.length - 1; i >= 0; i--) {
      var dot = dots[i];
      var p = (now - dot.t0) / dot.dur;
      if (p < 0) continue;
      if (p >= 1) {
        dot.el.remove();
        dots.splice(i, 1);
        continue;
      }
      var x, y;
      if (p < 0.42) {
        var q = p / 0.42;
        x = 110 + (430 - 110) * q;
        y = 90;
      } else {
        var r = (p - 0.42) / 0.58;
        x = 430 + (740 - 430) * r;
        y = 90 + (LANE_Y[dot.lane] - 90) * r;
      }
      dot.el.setAttribute("cx", x.toFixed(1));
      dot.el.setAttribute("cy", y.toFixed(1));
    }
    requestAnimationFrame(animate);
  }

  // ---------------------------------------------------------- actions
  function post(path, body) {
    return fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {})
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
        return data;
      });
    });
  }

  function pause(number) {
    if (!unlocked) return;
    post("/api/act", { action: "pause", server: number }).then(function () {
      toast("Server " + number + " dimatikan. Trafik dialihkan.", "warn");
    }).catch(function (error) {
      toast(error.message, "bad");
    });
  }

  function sendLoad() {
    var count = parseInt($("count").value, 10);
    var pace = parseInt($("pace").value, 10);
    if (!count || count < 1 || count > 1000) {
      toast("Jumlah harus 1 sampai 1000", "bad");
      return;
    }
    if (!pace || pace < 50 || pace > 400) {
      toast("Laju harus 50 sampai 400", "bad");
      return;
    }
    var button = $("send");
    button.disabled = true;
    post("/api/act", { action: "load", count: count, pace: pace }).then(function () {
      toast(fmt(count) + " request dikirim", "good");
    }).catch(function (error) {
      toast(error.message, "bad");
      button.disabled = false;
    });
  }

  function unlock() {
    var code = $("code").value.replace(/\D/g, "").slice(0, 6);
    if (code.length !== 6) {
      $("codeStatus").textContent = "Kode harus 6 digit.";
      return;
    }
    post("/api/unlock", { code: code }).then(function () {
      unlocked = true;
      $("code").value = "";
      $("codeStatus").textContent = "Kendali terbuka 2 jam di browser ini.";
      $("lock").hidden = false;
      toast("Kendali terbuka. Tombol matikan muncul di kartu server.", "good");
    }).catch(function (error) {
      $("codeStatus").textContent = error.message;
    });
  }

  function lock() {
    post("/api/lock", {}).then(function () {
      unlocked = false;
      $("lock").hidden = true;
      $("codeStatus").textContent = "Kendali dikunci lagi.";
      toast("Kendali dikunci", "warn");
    });
  }

  // ---------------------------------------------------------- wiring
  $("presets").addEventListener("click", function (event) {
    var button = event.target.closest("button[data-count]");
    if (!button) return;
    selected = parseInt(button.getAttribute("data-count"), 10);
    $("count").value = selected;
    var all = $("presets").querySelectorAll("button");
    for (var i = 0; i < all.length; i++) {
      all[i].setAttribute("aria-pressed", all[i] === button ? "true" : "false");
    }
  });

  $("send").addEventListener("click", sendLoad);
  $("unlock").addEventListener("click", unlock);
  $("lock").addEventListener("click", lock);
  $("code").addEventListener("keydown", function (event) {
    if (event.key === "Enter") unlock();
  });

  fetch("/api/session", { cache: "no-store" })
    .then(function (res) { return res.json(); })
    .then(function (data) {
      unlocked = !!data.unlocked;
      $("lock").hidden = !unlocked;
      if (data.presenter) $("codeBox").open = true;
    })
    .catch(function () {});

  buildNodes();
  var source = new EventSource("/api/stream");
  source.onmessage = function (event) {
    try {
      render(JSON.parse(event.data));
    } catch (error) { /* abaikan paket rusak */ }
  };
  source.onerror = function () {
    setLive("off", "menyambung ulang");
  };

  setInterval(function () {
    if (Date.now() - lastPayload > 5000) {
      fetch("/api/state", { cache: "no-store" })
        .then(function (res) { return res.json(); })
        .then(render)
        .catch(function () { setLive("off", "terputus"); });
    }
  }, 3000);

  if (!reduceMotion) {
    requestAnimationFrame(animate);
  }
})();
