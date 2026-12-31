// Shows an empty page to anyone whose computer is set to a Russian time zone.
// Nothing is looked up or sent anywhere: the browser already knows its own time zone.
// Crimea (Europe/Simferopol) is Ukraine and is not on the list.
(function () {
  var zones = [
    "Europe/Kaliningrad", "Europe/Moscow", "Europe/Kirov", "Europe/Volgograd", "Europe/Astrakhan",
    "Europe/Saratov", "Europe/Ulyanovsk", "Europe/Samara", "Asia/Yekaterinburg", "Asia/Omsk",
    "Asia/Novosibirsk", "Asia/Barnaul", "Asia/Tomsk", "Asia/Novokuznetsk", "Asia/Krasnoyarsk",
    "Asia/Irkutsk", "Asia/Chita", "Asia/Yakutsk", "Asia/Khandyga", "Asia/Vladivostok",
    "Asia/Ust-Nera", "Asia/Sakhalin", "Asia/Magadan", "Asia/Srednekolymsk", "Asia/Kamchatka",
    "Asia/Anadyr"
  ];
  var zone = "";
  try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch (e) { /* unknown: show the site */ }
  if (zones.indexOf(zone) === -1) return;
  window.stop();
  document.documentElement.innerHTML = "";
})();
