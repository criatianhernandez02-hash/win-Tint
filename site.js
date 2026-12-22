// Sections ease in. First module in the file on purpose: if anything below it throws, the content is already safe.
(function () {
  clearTimeout(window.__reveal);                      // site.js is alive; the blank-page guard is not needed
  var els = document.querySelectorAll('.reveal');
  if (!('IntersectionObserver' in window)) { els.forEach(function (el) { el.classList.add('is-in'); }); return; }
  var io = new IntersectionObserver(function (en) { en.forEach(function (x) { if (x.isIntersecting) { x.target.classList.add('is-in'); io.unobserve(x.target); } }); }, { threshold: 0.12 });
  els.forEach(function (el) { io.observe(el); });
})();

// The hero clip. A <video> handles its own buffering, but autoplay is refused often enough — a reduced-motion
// preference, a data saver, some iOS states — that the page must not depend on it. If it has not started shortly
// after load, drop to the final frame so nobody sits looking at a dirty car forever.
// It starts here, not from an autoplay attribute, so a visitor who asked for less motion gets the clean car as a still
// and can still press Play. The button beside the AI label pauses the film, and plays it again once it has ended.
(function () {
  var v = document.querySelector('.car-film'), toggle = document.getElementById('film-toggle');
  if (!v) return;
  function start() { var p = v.play(); if (p && p.catch) p.catch(function () {}); }
  if (toggle) {
    var sync = function () {
      toggle.classList.toggle('is-paused', v.paused || v.ended);
      toggle.setAttribute('aria-label', v.ended ? 'Play the film again' : v.paused ? 'Play the film' : 'Pause the film');
    };
    ['play', 'pause', 'ended'].forEach(function (e) { v.addEventListener(e, sync); });
    toggle.addEventListener('click', function () { if (v.paused || v.ended) start(); else v.pause(); });
    toggle.hidden = false;
    sync();
  }
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { v.poster = 'hero-still.jpg'; return; }
  start();
  setTimeout(function () {
    if (v.currentTime === 0 || v.paused) { v.poster = 'hero-still.jpg'; }
  }, 2200);
})();

// Anchor jumps have to clear the sticky banner + header, whose height depends on how the banner wraps.
(function () {
  var bar = document.querySelector('.topbar');
  if (!bar) return;
  function measure() { document.documentElement.style.setProperty('--topbar', (bar.offsetHeight + 8) + 'px'); }
  measure();
  if (window.ResizeObserver) new ResizeObserver(measure).observe(bar); else window.addEventListener('resize', measure);
})();

// Shade picker: a drawing of the side windows (inline SVG). The rear side window takes the film you pick; the
// front window stays clear. Buttons and the slider stay in step; the drawing, its tag and its spoken label follow.
(function () {
  var film = document.getElementById('shade-film'), range = document.getElementById('shade-range');
  if (!film || !range) return;
  var art = document.getElementById('shade-art'), tag = document.getElementById('shade-tag');
  var btns = Array.prototype.slice.call(document.querySelectorAll('.shade'));
  var book = document.getElementById('shade-book'), words = document.getElementById('shade-book-text'), base = book && book.getAttribute('href');
  // slider position (0 to 1) to how dark the drawn film is: each preset lands near "1 minus the light let through"
  var stops = [[0, 0], [0.3, 0.5], [0.55, 0.65], [0.8, 0.8], [1, 0.95]];
  function dark(v) {
    for (var i = 1; i < stops.length; i++) {
      var a = stops[i - 1], b = stops[i];
      if (v <= b[0]) return a[1] + (b[1] - a[1]) * (v - a[0]) / (b[0] - a[0]);
    }
    return stops[stops.length - 1][1];
  }
  function set(v, from) {
    var hit = btns.filter(function (b) { return Math.abs(Number(b.getAttribute('data-v')) - v) < 0.06; })[0];
    var label = hit ? hit.textContent.trim() : Math.round(v * 100) + '% of full tint';
    film.style.opacity = dark(v).toFixed(3);
    if (tag) tag.textContent = 'Rear \u00b7 ' + label;
    if (art) art.setAttribute('aria-label', 'Drawing of a car\u2019s side windows. The front window has no film; the rear side window is shown ' +
      (label === 'Clear' ? 'clear' : 'with ' + label + (hit ? ' film' : '')) + '.');
    range.setAttribute('aria-valuetext', label);
    if (book) {
      if (words) words.textContent = 'Book online with ' + label;
      book.setAttribute('href', base + (base.indexOf('?') < 0 ? '?' : '&') + 'shade=' + encodeURIComponent(label));
    }
    if (from !== 'range') range.value = Math.round(v * 100);
    btns.forEach(function (b) { b.setAttribute('aria-pressed', b === hit ? 'true' : 'false'); });
  }
  btns.forEach(function (b) { b.addEventListener('click', function () { set(Number(b.getAttribute('data-v'))); }); });
  range.addEventListener('input', function () { set(range.value / 100, 'range'); });
})();


