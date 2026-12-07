/* Appearance: theme, text size and font. Shared by index.html and admin.html.
   Load in <head> so the saved choice applies before the page paints.
   Any element with [data-appearance] opens the panel. */
(function(){
  const KEY = 'ayp.ui';
  const THEMES = [
    {id:'bright',   mode:'light', name:'Bright',         desc:'Crisp white',                     bg:'#F3F5F9', card:'#FFFFFF'},
    {id:'paper',    mode:'light', name:'Warm Paper',     desc:'Soft, easy on the eyes',          bg:'#F4EFE6', card:'#FFFCF6'},
    {id:'slate',    mode:'light', name:'Cool Slate',     desc:'Muted daylight',                  bg:'#E6EAF0', card:'#F3F5F8'},
    {id:'sepia',    mode:'light', name:'Sepia',          desc:'Tinted paper, warms charts too',  bg:'#EEE3CC', card:'#F8EFDC'},
    {id:'contrast', mode:'light', name:'High contrast',  desc:'Darkest text, strongest lines',   bg:'#FFFFFF', card:'#FFFFFF'},
    {id:'dark',     mode:'dark',  name:'Dark',           desc:'Classic dark',                    bg:'#0F1115', card:'#181B21'},
    {id:'midnight', mode:'dark',  name:'Midnight',       desc:'Deep navy, low glare',            bg:'#0A1120', card:'#111A2D'},
    {id:'ocean',    mode:'dark',  name:'Ocean',          desc:'Teal-tinted dark, tints charts',  bg:'#06181A', card:'#0C2326'},
    {id:'msolid',   mode:'dark',  name:'Midnight Solid', desc:'Flat navy, no shadows',           bg:'#0A1120', card:'#0A1120'},
  ];
  const FONTS = [
    {id:'inter',     name:'Inter',                 desc:'Default · clean and compact',            css:"Inter",                  g:'Inter:wght@400;500;600;700'},
    {id:'atkinson',  name:'Atkinson Hyperlegible', desc:'Made for low vision · easiest to read',   css:"'Atkinson Hyperlegible'", g:'Atkinson+Hyperlegible:wght@400;700'},
    {id:'lexend',    name:'Lexend',                desc:'Wide and calm · eases reading',           css:"Lexend",                 g:'Lexend:wght@400;500;600;700;800'},
    {id:'nunito',    name:'Nunito',                desc:'Rounded and friendly',                    css:"Nunito",                 g:'Nunito:wght@400;600;700;800'},
    {id:'source',    name:'Source Sans 3',         desc:'Classic, report-like',                    css:"'Source Sans 3'",        g:'Source+Sans+3:wght@400;600;700;800'},
    {id:'noto',      name:'Noto Sans',             desc:'Best for Hausa, Yoruba and Igbo accents', css:"'Noto Sans'",            g:'Noto+Sans:wght@400;600;700;800'},
    {id:'jakarta',   name:'Plus Jakarta Sans',     desc:'Modern and crisp',                        css:"'Plus Jakarta Sans'",    g:'Plus+Jakarta+Sans:wght@400;600;700;800'},
  ];
  const SIZES = [85, 92, 100, 110, 120, 135, 150];
  const DEF = {theme:'bright', size:2, font:'inter'};

  const read = () => { try { return Object.assign({}, DEF, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { return Object.assign({}, DEF); } };
  const save = s => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {} };
  let state = read();
  if (!THEMES.find(t => t.id === state.theme)) state.theme = DEF.theme;
  if (!FONTS.find(f => f.id === state.font)) state.font = DEF.font;
  state.size = Math.min(SIZES.length - 1, Math.max(0, state.size | 0));

  const loaded = new Set(['inter', 'jakarta']);
  function loadFont(ids){
    const need = ids.filter(id => !loaded.has(id));
    if (!need.length) return;
    need.forEach(id => loaded.add(id));
    const l = document.createElement('link');
    l.rel = 'stylesheet';
    l.href = 'https://fonts.googleapis.com/css2?' + need.map(id => 'family=' + FONTS.find(f => f.id === id).g).join('&') + '&display=swap';
    document.head.appendChild(l);
  }
  function apply(){
    const r = document.documentElement, t = THEMES.find(x => x.id === state.theme), f = FONTS.find(x => x.id === state.font);
    r.dataset.theme = t.id; r.dataset.mode = t.mode;
    r.style.setProperty('--z', SIZES[state.size] / 100);
    r.style.setProperty('--font', f.css + ',system-ui,sans-serif');
    r.style.setProperty('--head', (f.id === 'inter' ? "'Plus Jakarta Sans'," : f.css + ',') + 'Inter,sans-serif');
    loadFont([f.id]);
  }
  apply();

  const CHECK = '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5L20 7"/></svg>';
  let pop, tab = 'theme', opener = null;
  function body(){
    if (tab === 'theme'){
      const item = t => `<button class="ap-item${t.id === state.theme ? ' on' : ''}" data-ap-theme="${t.id}" role="menuitemradio" aria-checked="${t.id === state.theme}">
        <span class="ap-sw" style="background:${t.bg}"><span style="background:${t.card};border:1px solid ${t.mode === 'dark' ? 'rgba(255,255,255,.12)' : 'rgba(15,23,42,.12)'}"><i style="background:#2E9E78"></i></span></span>
        <span><span class="ap-n" style="display:block">${t.name}</span><span class="ap-d" style="display:block">${t.desc}</span></span><span class="ap-chk">${CHECK}</span></button>`;
      return `<div class="ap-grp">Light</div>${THEMES.filter(t => t.mode === 'light').map(item).join('')}<div class="ap-sep"></div><div class="ap-grp">Dark</div>${THEMES.filter(t => t.mode === 'dark').map(item).join('')}`;
    }
    return `<div class="ap-size"><div class="t">Text size</div><div class="r"><button data-ap-size="-1" aria-label="Smaller text"${state.size === 0 ? ' disabled' : ''}>A−</button>
      <div class="ap-dots" aria-hidden="true">${SIZES.map((s, i) => `<i class="${i <= state.size ? 'f' : ''}"></i>`).join('')}</div>
      <button data-ap-size="1" aria-label="Larger text"${state.size === SIZES.length - 1 ? ' disabled' : ''}>A+</button></div><div class="ap-pct" aria-live="polite">${SIZES[state.size]}%</div></div>
      <div class="ap-grp">Font</div>${FONTS.map(f => `<button class="ap-item${f.id === state.font ? ' on' : ''}" data-ap-font="${f.id}" role="menuitemradio" aria-checked="${f.id === state.font}">
        <span class="ap-aa" style="font-family:${f.css},sans-serif">Aa</span><span><span class="ap-n" style="display:block;font-family:${f.css},sans-serif">${f.name}</span><span class="ap-d" style="display:block">${f.desc}</span></span><span class="ap-chk">${CHECK}</span></button>`).join('')}`;
  }
  function draw(){
    pop.innerHTML = `<div class="ap-tabs" role="tablist"><button role="tab" data-ap-tab="theme" class="${tab === 'theme' ? 'on' : ''}" aria-selected="${tab === 'theme'}">Theme</button><button role="tab" data-ap-tab="text" class="${tab === 'text' ? 'on' : ''}" aria-selected="${tab === 'text'}">Text &amp; font</button></div><div class="ap-body" role="menu">${body()}</div>`;
  }
  function place(){
    const b = opener.getBoundingClientRect(), w = pop.offsetWidth;
    pop.style.top = Math.min(b.bottom + 8, innerHeight - 120) + 'px';
    pop.style.left = Math.max(12, Math.min(b.right - w, innerWidth - w - 12)) + 'px';
  }
  function open(btn){
    if (!pop){ pop = document.createElement('div'); pop.className = 'ap-pop'; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Appearance'); document.body.appendChild(pop); }
    opener = btn; draw(); pop.hidden = false; place();
    document.querySelectorAll('[data-appearance]').forEach(b => b.setAttribute('aria-expanded', b === btn));
    if (tab === 'text') loadFont(FONTS.map(f => f.id));
    const on = pop.querySelector('.ap-item.on') || pop.querySelector('button'); on && on.focus();
  }
  function close(focus){
    if (!pop || pop.hidden) return;
    pop.hidden = true;
    document.querySelectorAll('[data-appearance]').forEach(b => b.setAttribute('aria-expanded', 'false'));
    if (focus && opener) opener.focus();
  }
  document.addEventListener('click', e => {
    const btn = e.target.closest('[data-appearance]');
    if (btn){ pop && !pop.hidden && opener === btn ? close() : open(btn); return; }
    if (!pop || pop.hidden) return;
    if (!pop.contains(e.target)){ close(); return; }
    const t = e.target.closest('[data-ap-tab]'), th = e.target.closest('[data-ap-theme]'), f = e.target.closest('[data-ap-font]'), s = e.target.closest('[data-ap-size]');
    if (t){ tab = t.dataset.apTab; if (tab === 'text') loadFont(FONTS.map(x => x.id)); }
    if (th) state.theme = th.dataset.apTheme;
    if (f) state.font = f.dataset.apFont;
    if (s) state.size = Math.min(SIZES.length - 1, Math.max(0, state.size + Number(s.dataset.apSize)));
    if (t || th || f || s){
      const sc = pop.querySelector('.ap-body').scrollTop; save(state); apply(); draw(); pop.querySelector('.ap-body').scrollTop = sc; place();
      document.dispatchEvent(new CustomEvent('appearancechange', {detail:state}));
    }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') close(true); });
  addEventListener('resize', () => { if (pop && !pop.hidden) place(); });
  window.Appearance = {
    button: () => '<button class="ap-btn" data-appearance aria-haspopup="dialog" aria-expanded="false" aria-label="Appearance: theme, text size and font" title="Appearance"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.7-.9 1.4-1.9-.3-1 .3-2.1 1.4-2.1H17a4 4 0 0 0 4-4c0-5.5-4-10-9-10z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10.5" cy="7" r="1.2"/><circle cx="15.5" cy="7.5" r="1.2"/></svg></button>',
  };
})();
