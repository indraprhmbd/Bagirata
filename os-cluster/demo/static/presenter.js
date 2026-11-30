(function () {
  "use strict";

  var unlocked = false;
  var codeExpires = 0;
  var lastPayload = 0;
  var refs = [];
  var currentCode = "";
  var codeHidden = false;
  try {
    codeHidden = localStorage.getItem("bagirata_hide_code") === "1";
  } catch (e) {}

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

  function toast(text, kind) {
    var box = $("toasts");
    while (box.children.length >= 3) box.removeChild(box.firstChild);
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

  function drawQr(url) {
    try {
      var qr = window.qrcode(0, "M");
      qr.addData(url);
      qr.make();
      $("qr").innerHTML = qr.createSvgTag(4, 2);
      $("demoUrl").textContent = url;
      var modalBox = $("qrModalBox");
      if (modalBox) {
        modalBox.innerHTML = qr.createSvgTag(8, 2);
      }
      var modalUrl = $("qrModalUrl");
      if (modalUrl) {
        modalUrl.textContent = url;
      }
    } catch (error) {
      $("qr").textContent = "QR gagal dibuat";
    }
  }

  function openQrModal() {
    var modal = $("qrModal");
    if (!modal) return;
    modal.hidden = false;
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function closeQrModal() {
    var modal = $("qrModal");
    if (!modal) return;
    modal.hidden = true;
    modal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
  }

  function renderCodeDisplay() {
    var codeEl = $("code");
    var btn = $("toggleCode");
    var iconEye = $("iconEye");
    var iconEyeOff = $("iconEyeOff");
    if (!codeEl) return;

    if (codeHidden) {
      codeEl.textContent = "••••••";
      codeEl.setAttribute("aria-label", "Kode disembunyikan");
      if (btn) {
        btn.title = "Tampilkan kode";
        btn.setAttribute("aria-label", "Tampilkan kode");
      }
      if (iconEye) iconEye.style.display = "";
      if (iconEyeOff) iconEyeOff.style.display = "none";
    } else {
      codeEl.textContent = currentCode || "------";
      codeEl.removeAttribute("aria-label");
      if (btn) {
        btn.title = "Sembunyikan kode";
        btn.setAttribute("aria-label", "Sembunyikan kode");
      }
      if (iconEye) iconEye.style.display = "none";
      if (iconEyeOff) iconEyeOff.style.display = "";
    }
  }

  function toggleCodeVisibility() {
    codeHidden = !codeHidden;
    try {
      localStorage.setItem("bagirata_hide_code", codeHidden ? "1" : "0");
    } catch (e) {}
    renderCodeDisplay();
  }

  function showCode(data) {
    currentCode = data.code || "";
    renderCodeDisplay();
    codeExpires = Date.now() + (data.expires_in || 0) * 1000;
    drawQr(data.demo_url || "https://demo.go4.my.id");
    tickCode();
  }

  function tickCode() {
    if (!codeExpires) {
      $("codeMeta").textContent = "belum ada kode";
      return;
    }
    var left = Math.max(0, Math.round((codeExpires - Date.now()) / 1000));
    if (left <= 0) {
      $("codeMeta").textContent = "kode kedaluwarsa, buat kode baru";
      return;
    }
    var minutes = Math.floor(left / 60);
    var seconds = left % 60;
    $("codeMeta").textContent = "berlaku " + minutes + " menit " + String(seconds).padStart(2, "0") + " detik";
  }

  function loadCode(regenerate) {
    var request = regenerate
      ? post("/api/code", {})
      : fetch("/api/code", { cache: "no-store" }).then(function (res) {
          return res.json().then(function (data) {
            if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
            return data;
          });
        });
    return request.then(function (data) {
      showCode(data);
      return post("/api/unlock", { code: data.code }).then(function () {
        unlocked = true;
        toast(regenerate ? "Kode baru aktif" : "Panel siap", "good");
      });
    }).catch(function (error) {
      toast(error.message, "bad");
    });
  }

  function buildServers() {
    var host = $("servers");
    host.innerHTML = "";
    refs = [];
    for (var i = 1; i <= 3; i++) {
      var row = document.createElement("div");
      row.className = "ctl-row";

      var name = document.createElement("div");
      name.className = "name";
      name.textContent = "Server " + i;
      var state = document.createElement("small");
      state.textContent = "-";
      name.appendChild(state);

      var down = document.createElement("button");
      down.type = "button";
      down.className = "btn danger";
      down.textContent = "Matikan";
      down.addEventListener("click", function (number) {
        return function () { act("pause", number); };
      }(i));

      var up = document.createElement("button");
      up.type = "button";
      up.className = "btn";
      up.textContent = "Hidupkan";
      up.addEventListener("click", function (number) {
        return function () { act("resume", number); };
      }(i));

      row.appendChild(name);
      row.appendChild(down);
      row.appendChild(up);
      host.appendChild(row);
      refs.push({ row: row, state: state, down: down, up: up });
    }
  }

  function renderServers(payload) {
    var nodes = (payload.cluster && payload.cluster.nodes) || [];
    var paused = payload.paused || {};
    for (var i = 0; i < refs.length; i++) {
      var node = nodes[i];
      var ref = refs[i];
      var number = String(i + 1);
      if (!node) {
        ref.state.textContent = "tidak ada";
        continue;
      }
      var isUp = node.status === "UP";
      var isDown = node.status === "DOWN";
      var remaining = paused[number];
      ref.state.textContent = (isUp ? "HIDUP" : isDown ? "MATI" : "TERTUNDA") +
        (remaining ? ", pulih dalam " + remaining + " detik" : "");
      ref.down.disabled = !unlocked || isDown || !!remaining;
      ref.up.disabled = !unlocked || isUp;
      ref.row.style.opacity = isUp ? "1" : "0.85";
    }
  }

  function render(payload) {
    lastPayload = Date.now();
    var cluster = payload.cluster || {};
    var totals = cluster.totals || {};
    $("total").textContent = fmt(totals.requests);
    $("rps").textContent = fmt(Math.round(totals.rps || 0));
    $("errors").textContent = fmt(totals.errors);
    $("queue").textContent = fmt(payload.queue);
    var job = payload.job;
    if (job) {
      var failInfo = job.fail ? ", gagal " + job.fail + (job.fail_5xx || job.fail_timeout ? " (5xx:" + (job.fail_5xx||0) + ", to:" + (job.fail_timeout||0) + ")" : "") : ", 0 gagal";
      $("job").textContent = job.state + " " + fmt(job.sent) + "/" + fmt(job.count) + failInfo;
    } else {
      $("job").textContent = "-";
    }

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
    renderServers(payload);
  }

  function act(action, number) {
    if (!unlocked) {
      toast("Panel belum terbuka", "bad");
      return;
    }
    post("/api/act", { action: action, server: number }).then(function () {
      toast(action === "pause"
        ? "Server " + number + " dimatikan, pulih otomatis dalam 45 detik"
        : "Server " + number + " dihidupkan", action === "pause" ? "warn" : "good");
    }).catch(function (error) {
      toast(error.message, "bad");
    });
  }

  function healAll() {
    post("/api/act", { action: "resume_all", server: 1 }).then(function () {
      toast("Semua server dihidupkan", "good");
    }).catch(function (error) {
      toast(error.message, "bad");
    });
  }

  $("regen").addEventListener("click", function () { loadCode(true); });
  $("heal").addEventListener("click", healAll);

  function triggerLoad(body, desc) {
    post("/api/act", Object.assign({ action: "load" }, body)).then(function (data) {
      currentJobId = data.job;
      toast(desc + " dimulai", "good");
    }).catch(function (error) {
      toast(error.message, "bad");
    });
  }

  var currentJobId = null;

  $("sim10k").addEventListener("click", function () {
    triggerLoad({ count: 10000, pace: 600 }, "Simulasi 10.000 request");
  });
  $("sim30s").addEventListener("click", function () {
    triggerLoad({ duration: 30, pace: 500 }, "Simulasi 30 detik (500 req/s)");
  });
  $("sim60s").addEventListener("click", function () {
    triggerLoad({ duration: 60, pace: 500 }, "Simulasi 60 detik (500 req/s)");
  });
  $("simStop").addEventListener("click", function () {
    if (!currentJobId) {
      toast("Tidak ada job aktif yang tercatat", "warn");
      return;
    }
    post("/api/act", { action: "cancel", job: currentJobId }).then(function () {
      toast("Simulasi beban dihentikan", "good");
    }).catch(function (error) {
      toast(error.message, "bad");
    });
  });

  $("customRun").addEventListener("click", function () {
    var dur = parseInt($("customDur").value, 10);
    var count = parseInt($("customCount").value, 10);
    var pace = parseInt($("customPace").value, 10) || 500;
    if (dur && dur > 0) {
      triggerLoad({ duration: dur, pace: pace }, "Simulasi " + dur + " detik (" + pace + " req/s)");
    } else if (count && count > 0) {
      triggerLoad({ count: count, pace: pace }, "Simulasi " + fmt(count) + " request (" + pace + " req/s)");
    } else {
      toast("Isi jumlah atau durasi yang valid", "bad");
    }
  });

  var btnQrModal = $("btnQrModal");
  if (btnQrModal) btnQrModal.addEventListener("click", openQrModal);

  var qrThumb = $("qr");
  if (qrThumb) {
    qrThumb.addEventListener("click", openQrModal);
    qrThumb.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        openQrModal();
      }
    });
  }

  var qrModalClose = $("qrModalClose");
  if (qrModalClose) qrModalClose.addEventListener("click", closeQrModal);

  var qrModalBackdrop = $("qrModalBackdrop");
  if (qrModalBackdrop) qrModalBackdrop.addEventListener("click", closeQrModal);

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" || event.key === "Esc") {
      closeQrModal();
    }
  });

  var toggleCodeBtn = $("toggleCode");
  if (toggleCodeBtn) {
    toggleCodeBtn.addEventListener("click", toggleCodeVisibility);
  }
  renderCodeDisplay();

  buildServers();
  loadCode(false);
  setInterval(tickCode, 1000);

  var source = new EventSource("/api/stream");
  source.onmessage = function (event) {
    try {
      render(JSON.parse(event.data));
    } catch (error) { /* abaikan */ }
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
})();
