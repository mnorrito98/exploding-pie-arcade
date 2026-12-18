(() => {
  const games = [...window.ARCADE_GAMES];
  // Fisher-Yates shuffle. Avoid an identical consecutive order where storage is available.
  for (let i = games.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [games[i], games[j]] = [games[j], games[i]];
  }
  try {
    const key = 'eps-arcade-machine-order';
    const order = () => JSON.stringify(games.map(g => g.id));
    if (games.length > 1 && sessionStorage.getItem(key) === order()) games.push(games.shift());
    sessionStorage.setItem(key, order());
  } catch {} // Still shuffle when storage is blocked.

  const shelf = document.querySelector('#machines');
  const sel = document.querySelector('#selection');
  const dialog = document.querySelector('#player');
  const content = document.querySelector('#playerContent');
  const full = document.querySelector('#fullscreen');
  let index = 0, opener = null;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const colors = g => `--c:${g.color};--dark:${g.dark};--light:${g.light};--marquee:${g.id.startsWith('itch-') && g.marquee ? g.marquee : g.light}`;
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  function playerURL(game) {
    if (!game.web) return null;
    try {
      const u = new URL(game.embed);
      if (u.protocol === 'https:' && u.host === 'itch.io' && /^\/embed-upload\/[1-9]\d*\/?$/.test(u.pathname)) return u.href;
    } catch {}
    return null;
  }
  shelf.innerHTML = games.map(g => `<button class="machine" data-id="${esc(g.id)}" style="${colors(g)}" aria-label="Select ${esc(g.title)}" aria-pressed="false"><div class="cabinet"><div class="cabtop">${esc(g.title)}</div><div class="bezel"><div class="screen"><img src="${esc(g.art)}" alt=""></div></div><div class="controls"><span class="stick"></span><span class="buttons"><i></i><i></i><i></i></span></div><div class="base"><span class="coin"></span></div></div><small>${esc(g.title)}</small></button>`).join('');
  const machines = [...shelf.querySelectorAll('.machine')];
  shelf.querySelectorAll('img').forEach(img => img.addEventListener('error', () => {
    if (!img.src.endsWith('/assets/logo.svg')) img.src = 'assets/logo.svg';
  }));
  function select(i, scroll = true) {
    if (!games.length) {
      sel.textContent = 'No public games are currently available.';
      return;
    }
    index = (i + games.length) % games.length;
    const g = games[index], embedded = playerURL(g);
    machines.forEach((m,n) => {
      m.classList.toggle('active', n === index);
      m.setAttribute('aria-pressed', String(n === index));
    });
    document.querySelector('#counter').textContent = `MACHINE ${String(index+1).padStart(2,'0')} / ${String(games.length).padStart(2,'0')}`;
    const action = embedded
      ? '<button class="primary" id="launch">▶ Play game</button>'
      : `<a class="primary primary-link" href="${esc(g.url)}" target="_blank" rel="noopener">${g.web ? '▶ Play on itch.io ↗' : '↓ Download on itch.io ↗'}</a>`;
    sel.innerHTML = `<div><span class="eyebrow">${esc(g.genre)} · ${g.web ? 'BROWSER GAME' : 'DOWNLOADABLE GAME'}</span><h2>${esc(g.title)}</h2><p>${esc(g.description)}</p></div><div class="actions">${action}${embedded ? `<a class="link" href="${esc(g.url)}" target="_blank" rel="noopener">Details on itch.io ↗</a>` : ''}</div>`;
    const launchButton = document.querySelector('#launch');
    if (launchButton) launchButton.onclick = launch;
    if (scroll && !shelf.classList.contains('list-mode')) {
      const m = machines[index];
      shelf.scrollTo({
        left: shelf.scrollLeft + m.getBoundingClientRect().left - shelf.getBoundingClientRect().left - (shelf.clientWidth - m.offsetWidth)/2,
        behavior: reduced() ? 'auto' : 'smooth'
      });
    }
  }
  function launch() {
    const g = games[index], src = playerURL(g);
    if (!src || dialog.open) return;
    opener = document.activeElement;
    document.querySelector('#playerTitle').textContent = g.title;
    document.querySelector('#external').href = g.url;
    const frame = document.createElement('iframe');
    frame.title = g.title;
    frame.src = src;
    frame.allowFullscreen = true;
    frame.allow = 'fullscreen *; autoplay; gamepad';
    frame.setAttribute('loading','eager');
    const width = Number(g.embedWidth) || 960, height = Number(g.embedHeight) || 540;
    const aspect = width / (height + 40);
    frame.style.aspectRatio = String(aspect);
    frame.style.width = '100%';
    frame.style.height = 'auto';
    frame.style.maxHeight = '68vh';
    frame.style.minHeight = '180px';
    const wrap = document.createElement('div');
    wrap.className = 'game-player-wrap';
    wrap.style.maxWidth = `min(100%, calc(68vh * ${aspect}))`;
    wrap.append(frame);
    content.replaceChildren(wrap);
    full.hidden = false;
    full.onclick = () => {
      if (frame.requestFullscreen) frame.requestFullscreen().catch(() => {});
      else if (frame.webkitRequestFullscreen) frame.webkitRequestFullscreen();
    };
    dialog.showModal();
    document.querySelector('#close').focus();
  }
  machines.forEach((m,i) => m.onclick = () => select(i));
  document.querySelector('#prev').onclick = () => select(index-1);
  document.querySelector('#next').onclick = () => select(index+1);
  document.querySelector('#view').onclick = e => {
    const on = shelf.classList.toggle('list-mode');
    e.currentTarget.setAttribute('aria-pressed', String(on));
    e.currentTarget.textContent = on ? 'Arcade view' : 'List view';
  };
  document.querySelector('#close').onclick = () => dialog.close();
  dialog.addEventListener('close', () => {
    content.replaceChildren();
    full.hidden = true;
    if (opener?.isConnected) opener.focus();
  });
  document.addEventListener('keydown', e => {
    if (dialog.open || e.altKey || e.ctrlKey || e.metaKey || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
      select(index + (e.key === 'ArrowRight' ? 1 : -1));
      if (e.target.classList.contains('machine')) machines[index]?.focus({preventScroll:true});
    }
  });
  select(0,false);
})();
