/* Shashin Studio language switcher. Reads /assets/i18n.json, which holds every translation.
   English lives in the HTML. Text with no translation stays in English. */
(function () {
  "use strict";
  var LANGS = [
    ["en", "English"], ["ja", "日本語"], ["zh-CN", "简体中文"], ["ko", "한국어"],
    ["fr", "Français"], ["de", "Deutsch"], ["es", "Español"]
  ];
  var AUTO_DETECT = false; // true: first-time visitors start in their browser's language
  var KEY = "shashin-lang";
  var SRC = new URL("i18n.json", document.currentScript.src).href;
  var UNITS = "title, .nav-links a, .eyebrow, h1, h2, h3, p, li, .card-tags, .spec-label, .spec-val, " +
    "th, td, figcaption, .card-footer a, .card-footer span, footer > span:first-child, footer a";
  var LINK = /<a\s[^>]*>/g;
  var ATTRS = ["alt", "title", "aria-label"];

  var root = document.documentElement, current = "en", wanted = "en", items = [], strings = null, select;

  function norm(s) { return s.replace(/\s+/g, " ").trim(); }
  function key(s) { return norm(s).replace(LINK, "<a>"); } // links can change without losing the translation
  function ownLinks(text, en) { // put the page's own links into the translated text
    var links = en.match(LINK) || [], i = 0;
    return text.replace(LINK, function (a) { return links[i++] || a; });
  }
  function known(code) { return LANGS.some(function (l) { return l[0] === code; }) ? code : null; }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function save(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }

  function match(code) { // "ja-JP" -> "ja", any "zh" -> "zh-CN"
    code = (code || "").toLowerCase();
    var hit = LANGS.filter(function (l) {
      return l[0].toLowerCase() === code || l[0].split("-")[0] === code.split("-")[0];
    })[0];
    return hit ? hit[0] : null;
  }

  function collect() { // remember the English so it can be looked up and put back
    document.querySelectorAll(UNITS).forEach(function (el) {
      items.push({ el: el, attr: null, en: el.innerHTML, key: key(el.innerHTML) });
    });
    ATTRS.forEach(function (a) {
      document.querySelectorAll("[" + a + "]").forEach(function (el) {
        items.push({ el: el, attr: a, en: el.getAttribute(a), key: norm(el.getAttribute(a)) });
      });
    });
    var d = document.querySelector('meta[name="description"]');
    if (d) items.push({ el: d, attr: "content", en: d.content, key: norm(d.content) });
  }

  function render(lang) {
    var map = Object.create(null);
    if (lang !== "en") strings.forEach(function (s) { if (s[lang]) map[key(s.en)] = s[lang]; });
    items.forEach(function (it) {
      var text = map[it.key] ? ownLinks(map[it.key], it.en) : it.en;
      if (it.attr) it.el.setAttribute(it.attr, text);
      else if (it.el.innerHTML !== text) it.el.innerHTML = text;
    });
    root.lang = current = lang;
    select.value = lang;
  }

  function show(lang) {
    wanted = lang;
    if (lang === "en" || strings) { render(lang); return; }
    fetch(SRC).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (data) {
      strings = data.strings;
      if (wanted === lang) render(lang);
    }).catch(function (e) { // keep the page as it is and readable
      console.warn("i18n: translations did not load", e);
      if (wanted === lang) { wanted = current; select.value = current; }
    });
  }

  function choose(lang) {
    save(KEY, lang);
    var u = new URL(location.href);
    if (u.searchParams.has("lang")) { u.searchParams.delete("lang"); history.replaceState(null, "", u); }
    show(lang);
  }

  function build() {
    select = document.createElement("select");
    select.className = "lang-select";
    select.setAttribute("aria-label", "Language / 言語");
    LANGS.forEach(function (l) {
      var o = document.createElement("option");
      o.value = o.lang = l[0];
      o.textContent = l[1];
      select.appendChild(o);
    });
    select.addEventListener("change", function () { choose(select.value); });
    (document.querySelector(".nav-links") || document.querySelector("nav") || document.body).appendChild(select);
  }

  collect();
  build();
  var fromUrl = match(new URL(location.href).searchParams.get("lang"));
  if (fromUrl) save(KEY, fromUrl);
  show(fromUrl || known(load(KEY)) || (AUTO_DETECT && match(navigator.language)) || "en");
})();
