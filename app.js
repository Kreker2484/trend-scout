/* Search box for the trend scout page. Plain old JavaScript so it also runs on older iPhones. */
(function () {
  var box = document.getElementById('q'), form = document.getElementById('sf'), out = document.getElementById('out'), old = document.getElementById('old');
  var repo = form.getAttribute('data-repo'), data = null, timer = null;
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  function num(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function slug(q) { return q.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 60).replace(/^-+|-+$/g, '') || 'search'; }
  function load(url) { return fetch(url + '?t=' + Date.now()).then(function (r) { if (!r.ok) throw 0; return r.json(); }); }
  function sign(v) { return (v > 0 ? '+' : '') + num(v) + '%'; }
  function row(g) {
    var bits = [num(g.players) + ' players'];
    if (g.like) bits.push(g.like + '% likes');
    if (g.age) bits.push(num(g.age) + ' days old');
    if (g.per) bits.push(g.per + ' per 1K visits');
    if (g.day !== null && g.day !== undefined) bits.push(sign(g.day) + ' in 24 h');
    if (g.week !== null && g.week !== undefined) bits.push(sign(g.week) + ' in 7 days');
    return '<div class="row"><p><b><a href="https://www.roblox.com/games/' + esc(g.place) + '">' + esc(g.game) + '</a></b> <a class="r sm" href="https://www.rotrends.com/game/' + esc(g.u) + '">RoTrends</a></p><p class="sm">' + esc(bits.join(', ')) + '</p>' + (g.why ? '<p class="sm grow">' + esc(g.why.charAt(0).toUpperCase() + g.why.slice(1)) + '</p>' : '') + '</div>';
  }
  function rows(L, none) { return L.length ? L.map(row).join('') : '<p>' + none + '</p>'; }

  function show(d) {
    var t = new Date(d.at * 1000), h = '<h2>' + esc(d.q) + '</h2><p class="sm">Scanned ' + esc(t.toLocaleString()) + '. ' + num(d.count) + ' games with 50 or more players, ' + num(d.total) + ' players in total.</p>';
    h += '<div class="card">' + d.say.map(function (s) { return '<p>' + esc(s) + '</p>'; }).join('') + '</div>';
    h += '<h3 class="gap">Popular right now</h3>' + rows(d.popular, 'No games with 50 or more players came up.');
    h += '<h3 class="gap">Blowing up</h3>' + rows(d.hot, 'Nothing in this type is taking off right now.');
    if (d.hooks.length) h += '<h3 class="gap">Words the popular ones share</h3><p>' + d.hooks.map(function (w) { return '<span class="chip">' + esc(w[0]) + ' (' + w[1] + ')</span>'; }).join('') + '</p>';
    h += '<h3 class="gap">Ideas you could make</h3><p class="sm">The bot mixes your game type with what new Roblox games are winning with now. It has no AI, so treat these as starting points.</p>';
    h += d.ideas.map(function (i, k) {
      var p = i.proof.map(function (g) { return esc(g.game) + ' (' + num(g.players) + ')'; }).join(', ');
      return '<div class="card"><h3>' + (k + 1) + '. ' + esc(i.title) + '</h3><p>' + esc(i.what) + '</p><p><b>First version:</b> ' + esc(i.first) + '</p><p class="sm">' + (i.copies === null ? '' : 'Doing well with this now: ' + p + '. ' + (i.copies ? num(i.copies) + ' of the ' + num(d.count) + ' games found already do this.' : 'None of the ' + num(d.count) + ' games found do this yet.')) + '</p></div>';
    }).join('');
    h += '<h3 class="gap">Want deeper ideas?</h3><p class="sm">Send this to Claude.</p><div class="ask" id="pr">' + esc(d.prompt) + '</div><button type="button" class="btn" id="cp">Copy</button><p><a href="' + issue(d.q) + '" target="_blank" rel="noopener" class="scan" data-q="' + esc(d.q) + '">Scan this again</a></p>';
    out.innerHTML = h;
    document.getElementById('cp').onclick = function () {
      var b = this, r = document.createRange(), s = window.getSelection();
      r.selectNodeContents(document.getElementById('pr')); s.removeAllRanges(); s.addRange(r);
      try { b.textContent = document.execCommand('copy') ? 'Copied' : 'Hold the text to copy it'; } catch (e) { b.textContent = 'Hold the text to copy it'; }
    };
    hook();
  }

  function issue(q) { return 'https://github.com/' + repo + '/issues/new?title=' + encodeURIComponent('Scan: ' + q) + '&body=' + encodeURIComponent('Press the green Create button to start this scan. Then go back to the trend scout page.'); }
  function hook() {
    var a = out.querySelectorAll('.scan');
    for (var i = 0; i < a.length; i++) a[i].onclick = function () { wait(this.getAttribute('data-q')); };
  }
  function wait(q) {
    var from = Date.now() / 1000 - 60, s = slug(q), end = Date.now() + 20 * 60000, note = document.getElementById('note');
    if (!note) { note = document.createElement('div'); note.id = 'note'; note.className = 'card'; out.insertBefore(note, out.firstChild); }
    note.innerHTML = '<p><b>Press the green Create button on GitHub</b>, then come back here. The results show up on this page by themselves, usually in 2 to 5 minutes.</p>';
    clearInterval(timer);
    timer = setInterval(function () {
      if (Date.now() > end) { clearInterval(timer); note.innerHTML = '<p>No results yet. Check that you pressed Create on GitHub, then reload this page.</p>'; return; }
      load('s/' + s + '.json').then(function (d) { if (d.at > from) { clearInterval(timer); location.hash = 'q=' + s; show(d); recent(); } }, function () {});
    }, 15000);
  }

  function quick(q) {
    /* Instant results from the games the bot already tracks */
    var words = (q.toLowerCase().match(/\+?[a-z0-9']+/g) || []).filter(function (w) { return data.fill.indexOf(w) < 0 && w.length > 1; }), near = [];
    words.forEach(function (w) { near = near.concat(data.syn[w] || data.syn[w.replace(/s$/, '')] || []); });
    function has(L, n) { return L.filter(function (w) { return new RegExp('(^|[^a-z0-9])' + w.replace(/[.*+?^{}$()|[\]\\]/g, '\\$&') + '(s|es|ing)?([^a-z0-9]|$)', 'i').test(n); }).length; }
    var L = data.games.map(function (g) { return { g: g, m: 2 * has(words, g.game) + (has(near, g.game) ? 1 : 0) }; }).filter(function (x) { return x.m > 0; });
    L.sort(function (a, b) { return words.length > 1 && b.m !== a.m ? b.m - a.m : b.g.players - a.g.players; });
    return L.slice(0, 8).map(function (x) { return x.g; });
  }
  function start(q) {
    var s = slug(q), h = '<h2>' + esc(q) + '</h2><p><a class="btn scan" href="' + issue(q) + '" target="_blank" rel="noopener" data-q="' + esc(q) + '">Scan Roblox for this</a></p><p class="sm">Opens GitHub. Press the green Create button there and the full scan starts, with what is popular, what is blowing up and ideas.</p><div id="sv"></div><h3 class="gap">Already on the radar</h3><p class="sm">Matches from the games the bot tracks.</p><div id="qk"><p>Loading...</p></div>';
    clearInterval(timer); out.innerHTML = h; hook();
    function fill() { document.getElementById('qk').innerHTML = rows(quick(q), 'None of the tracked games match, so run the scan.'); }
    if (data) fill(); else load('games.json').then(function (d) { data = d; if (document.getElementById('qk')) fill(); }, function () { document.getElementById('qk').innerHTML = '<p>The list did not load. You can still run the scan.</p>'; });
    load('s/' + s + '.json').then(function (d) {
      var v = document.getElementById('sv'); if (!v) return;
      v.innerHTML = '<p><a href="#q=' + s + '">Open the scan from ' + esc(new Date(d.at * 1000).toLocaleString()) + '</a></p>';
    }, function () {});
  }
  function recent() {
    load('s/index.json').then(function (L) {
      old.innerHTML = L.length ? '<p class="sm">Your scans</p>' + L.map(function (x) { return '<a class="chip" href="#q=' + esc(x.s) + '">' + esc(x.q) + '</a>'; }).join('') : '';
    }, function () {});
  }
  function open() {
    var m = location.hash.match(/^#q=([a-z0-9-]+)$/);
    if (m) load('s/' + m[1] + '.json').then(function (d) { clearInterval(timer); show(d); out.scrollIntoView(); }, function () { out.innerHTML = '<p>That scan is not on the page yet. It can take a minute after the scan ends, so reload soon.</p>'; });
  }
  form.onsubmit = function (e) { e.preventDefault(); var q = box.value.replace(/\s+/g, ' ').trim().slice(0, 120); if (q) { box.blur(); start(q); } };
  window.onhashchange = open;
  recent(); open();
})();
