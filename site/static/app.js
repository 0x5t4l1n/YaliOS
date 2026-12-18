/* Search over search-index.json and copy buttons for code blocks. Both work only with JavaScript;
   the pages themselves are plain HTML and fully readable without it. */
(function () {
  "use strict";

  // ---- Copy buttons
  document.querySelectorAll(".codeblock").forEach(function (block) {
    var pre = block.querySelector("pre");
    if (!pre) return;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "copy";
    btn.textContent = "Copy";
    btn.setAttribute("aria-label", "Copy code to clipboard");
    var status = document.createElement("span");
    status.setAttribute("role", "status");
    status.className = "sr-status";
    btn.addEventListener("click", function () {
      var text = pre.innerText.replace(/\n$/, "");
      var done = function (ok) {
        btn.textContent = ok ? "Copied" : "Press Ctrl+C";
        status.textContent = ok ? "Code copied to clipboard" : "Copy failed, select the code and press Ctrl+C";
        setTimeout(function () { btn.textContent = "Copy"; }, 1800);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
      } else {
        var range = document.createRange();
        range.selectNodeContents(pre);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
        done(ok);
      }
    });
    block.appendChild(btn);
    block.appendChild(status);
  });

  // ---- Search
  var input = document.getElementById("search");
  var list = document.getElementById("search-results");
  if (!input || !list) return;
  var index = null, loading = null, active = -1;

  function load() {
    if (index) return Promise.resolve(index);
    if (!loading) {
      loading = fetch(input.getAttribute("data-index"))
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (d) { index = d; return d; });
    }
    return loading;
  }

  function close() {
    list.hidden = true;
    active = -1;
  }

  function snippet(text, words) {
    var lower = text.toLowerCase(), at = -1;
    for (var i = 0; i < words.length && at < 0; i++) at = lower.indexOf(words[i]);
    var start = Math.max(0, at - 40);
    return (start > 0 ? "\u2026" : "") + text.slice(start, start + 120).trim() + "\u2026";
  }

  function render(q) {
    var words = q.toLowerCase().split(/\s+/).filter(Boolean);
    list.innerHTML = "";
    if (!words.length) { close(); return; }
    var hits = index.map(function (p) {
      var hay = (p.title + " " + p.text).toLowerCase(), score = 0;
      for (var i = 0; i < words.length; i++) {
        var n = hay.split(words[i]).length - 1;
        if (!n) return null;
        score += n + (p.title.toLowerCase().indexOf(words[i]) >= 0 ? 20 : 0);
      }
      return { p: p, score: score };
    }).filter(Boolean).sort(function (a, b) { return b.score - a.score; });
    if (!hits.length) {
      var none = document.createElement("li");
      none.className = "none";
      none.textContent = "No pages match \u201c" + q + "\u201d.";
      list.appendChild(none);
    }
    hits.forEach(function (h) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = input.getAttribute("data-index").replace("search-index.json", "") + h.p.url;
      var t = document.createElement("strong");
      t.textContent = h.p.title;
      var s = document.createElement("span");
      s.textContent = snippet(h.p.text, words);
      a.appendChild(t);
      a.appendChild(s);
      li.appendChild(a);
      list.appendChild(li);
    });
    list.hidden = false;
    active = -1;
  }

  function move(delta) {
    var links = list.querySelectorAll("a");
    if (!links.length) return;
    active = (active + delta + links.length) % links.length;
    links.forEach(function (l, i) { l.setAttribute("aria-selected", i === active ? "true" : "false"); });
    links[active].scrollIntoView({ block: "nearest" });
  }

  input.form.addEventListener("submit", function (e) { e.preventDefault(); });
  input.addEventListener("input", function () {
    var q = input.value.trim();
    load().then(function () { render(q); }).catch(function () {
      list.innerHTML = '<li class="none">Search is unavailable right now.</li>';
      list.hidden = false;
    });
  });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { input.value = ""; close(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "Enter") {
      var links = list.querySelectorAll("a");
      var target = links[active >= 0 ? active : 0];
      if (target) window.location.href = target.href;
    }
  });
  document.addEventListener("click", function (e) {
    if (!e.target.closest(".search")) close();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
      e.preventDefault();
      input.focus();
    }
  });
})();
