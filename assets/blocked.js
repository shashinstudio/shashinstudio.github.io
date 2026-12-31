// Shows an empty page to visitors from Russia. Follows the region guard in whisper-windows-mcp,
// with the parts of it a browser can see: the named time zone and the languages.
// The zone is matched by name, not by the clock: Tokyo and Kyiv are different names from
// Vladivostok and Moscow, so they stay open even when the time is the same.
// Nothing is looked up or sent anywhere: the browser already knows both.
(function () {
  var russianZones = [
    "Europe/Kaliningrad", "Europe/Moscow", "Europe/Kirov", "Europe/Volgograd", "Europe/Astrakhan",
    "Europe/Saratov", "Europe/Ulyanovsk", "Europe/Samara", "Asia/Yekaterinburg", "Asia/Omsk",
    "Asia/Novosibirsk", "Asia/Barnaul", "Asia/Tomsk", "Asia/Novokuznetsk", "Asia/Krasnoyarsk",
    "Asia/Irkutsk", "Asia/Chita", "Asia/Yakutsk", "Asia/Khandyga", "Asia/Vladivostok",
    "Asia/Ust-Nera", "Asia/Sakhalin", "Asia/Magadan", "Asia/Srednekolymsk", "Asia/Kamchatka",
    "Asia/Anadyr", "W-SU"
  ];
  var ukrainianZones = ["Europe/Kyiv", "Europe/Kiev", "Europe/Uzhgorod", "Europe/Zaporozhye"];

  var zone = "", locale = "";
  try {
    var options = Intl.DateTimeFormat().resolvedOptions();
    zone = options.timeZone || "";
    locale = options.locale || "";
  } catch (e) { /* unknown: the languages below still count */ }

  var languages = [locale].concat(Array.prototype.slice.call(navigator.languages || [navigator.language || ""]));
  function has(code) {
    return languages.some(function (l) { return String(l).toLowerCase().split("-")[0] === code; });
  }

  // Many Ukrainians also have Russian in their browser. A Ukrainian time zone or the Ukrainian
  // language keeps the site open for them, at home and abroad.
  var ukrainian = ukrainianZones.indexOf(zone) !== -1 || has("uk");

  if (russianZones.indexOf(zone) === -1 && (!has("ru") || ukrainian)) return;
  window.stop();
  document.documentElement.innerHTML = "";
})();
