/* Accounts and sign-in, shared by admin.html and dashboard.html.
   Proof of concept: accounts live in this browser's localStorage and passwords are
   checked in the browser against a salted SHA-256 hash. Production needs a server-side login. */
(function(){
  const KEY = 'ayp.users', SKEY = 'ayp.session', VKEY = 'ayp.accountsVersion', HOURS = 8;
  /* Built-in account the admin team starts with: usertest / admintestpp (legacy unsalted hash). */
  const BOOT = {user:'usertest', name:'Built-in admin', role:'admin', salt:'', hash:'f6933e7a1828aa78b39e28640fc814cb87d27fb5f3ed7e9d5bebe1e4ae4676fc', active:true, created:0, by:'system'};
  const ROLES = {
    admin:  {label:'Admin',        desc:'Everything, including creating and managing user accounts', console:true, users:true},
    editor: {label:'Data manager', desc:'Admin console (sources, mapping, import, sync, publish) but not user accounts', console:true, users:false},
    viewer: {label:'Viewer',       desc:'Dashboard only', console:false, users:false},
  };
  /* Storage: if the browser blocks site data (e.g. Chrome "Block sites from saving data", some
     file:// setups), fall back to memory so sign-in still works for this tab. */
  const MEM = {};
  const store = (() => { try { const t = '__ayp_t'; localStorage.setItem(t, '1'); localStorage.removeItem(t); return localStorage; } catch (e) { return null; } })();
  const sstore = (() => { try { const t = '__ayp_t'; sessionStorage.setItem(t, '1'); sessionStorage.removeItem(t); return sessionStorage; } catch (e) { return null; } })();
  const sget = k => sstore ? sstore.getItem(k) : (MEM['s:' + k] ?? null);
  const sset = (k, v) => sstore ? sstore.setItem(k, v) : (MEM['s:' + k] = v);
  const sdel = k => sstore ? sstore.removeItem(k) : delete MEM['s:' + k];
  const read = (k, d) => { try { const v = store ? store.getItem(k) : MEM[k]; return v == null ? d : JSON.parse(v); } catch (e) { return d; } };
  const write = (k, v) => { const t = JSON.stringify(v); if (store) { try { store.setItem(k, t); return; } catch (e) {} } MEM[k] = t; };
  /* SHA-256: Web Crypto where available; crypto.subtle is missing on plain-http pages
     (anything other than https, localhost or file), so use a small built-in version there. */
  function sha256js(t){
    const K = [], H = [], isP = n => { for (let f = 2; f * f <= n; f++) if (n % f === 0) return false; return true; };
    for (let n = 2, c = 0; c < 64; n++) if (isP(n)){ if (c < 8) H[c] = (Math.pow(n, 1/2) % 1) * 2**32 | 0; K[c++] = (Math.pow(n, 1/3) % 1) * 2**32 | 0; }
    const b = [...new TextEncoder().encode(t)], L = b.length * 8; b.push(0x80); while (b.length % 64 !== 56) b.push(0);
    for (let i = 7; i >= 0; i--) b.push(i > 3 ? 0 : (L >>> (i * 8)) & 255);
    const r = (x, n) => (x >>> n) | (x << (32 - n)), w = new Array(64);
    for (let o = 0; o < b.length; o += 64){
      for (let i = 0; i < 16; i++) w[i] = (b[o+4*i] << 24) | (b[o+4*i+1] << 16) | (b[o+4*i+2] << 8) | b[o+4*i+3];
      for (let i = 16; i < 64; i++){ const s0 = r(w[i-15], 7) ^ r(w[i-15], 18) ^ (w[i-15] >>> 3), s1 = r(w[i-2], 17) ^ r(w[i-2], 19) ^ (w[i-2] >>> 10); w[i] = (w[i-16] + s0 + w[i-7] + s1) | 0; }
      let [a, bb, c, d, e, f, g, h] = H;
      for (let i = 0; i < 64; i++){
        const t1 = (h + (r(e, 6) ^ r(e, 11) ^ r(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0, t2 = ((r(a, 2) ^ r(a, 13) ^ r(a, 22)) + ((a & bb) ^ (a & c) ^ (bb & c))) | 0;
        h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = bb; bb = a; a = (t1 + t2) | 0;
      }
      [a, bb, c, d, e, f, g, h].forEach((x, i) => H[i] = (H[i] + x) | 0);
    }
    return H.map(x => (x >>> 0).toString(16).padStart(8, '0')).join('');
  }
  async function sha256(t){
    if (window.crypto && crypto.subtle){
      try { const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)); return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join(''); } catch (e) {}
    }
    return sha256js(t);
  }
  const hashOf = (u, p, salt) => sha256(salt ? `${salt}|${u}:${p}` : `${u}:${p}`);
  const newSalt = () => [...(window.crypto && crypto.getRandomValues ? crypto.getRandomValues(new Uint8Array(12)) : Array.from({length:12}, () => Math.random() * 256 | 0))].map(x => x.toString(16).padStart(2, '0')).join('');
  const norm = u => String(u || '').trim().toLowerCase();

  /* Shared accounts: accounts.js (window.AYP_ACCOUNTS = {version, users}) is published with the site so every
     browser knows the same accounts. They are merged with this browser's list: for the same username the newer
     change (updated) wins; a local account missing from the published file is kept only if it was created or
     changed after that file was published (not published yet), otherwise it was removed by an admin. */
  const PUB = (() => { const a = window.AYP_ACCOUNTS; return a && Array.isArray(a.users) ? a : {version:0, users:[]}; })();
  const stamp = x => x.updated || x.created || 0;
  function users(){
    let l = read(KEY, null);
    if (!Array.isArray(l) || !l.length) l = [BOOT];
    if (PUB.users.length && read(VKEY, 0) !== PUB.version){
      const pub = new Map(PUB.users.map(u => [u.user, u])), out = [];
      PUB.users.forEach(p => { const loc = l.find(x => x.user === p.user); out.push(loc && stamp(loc) > stamp(p) ? loc : p); });
      l.forEach(x => { if (!pub.has(x.user) && stamp(x) > PUB.version) out.push(x); });
      l = out; write(VKEY, PUB.version);
    }
    if (!l.length) l = [BOOT];
    write(KEY, l);
    return l;
  }
  /* The accounts file to publish: every account in this browser. */
  function exportFile(){
    const list = users().map(({last, ...u}) => u), version = Date.now();
    return {version, count:list.length, text:`/* Shared sign-in accounts for the AYP scorecard (generated by Admin console › Users › Download accounts.js).
   Replace accounts.js in the repository with this file and publish the site; every browser then knows these accounts.
   Passwords are stored as salted SHA-256 hashes; the repository is public, so use strong passwords. */
window.AYP_ACCOUNTS = ${JSON.stringify({version, users:list}, null, 1)};
`};
  }
  /* Accounts in this browser that differ from (or are missing in) the published file. */
  function unpublished(){ const pub = new Map(PUB.users.map(u => [u.user, u]));
    return users().filter(u => { const p = pub.get(u.user); return !p || p.hash !== u.hash || p.salt !== u.salt || p.role !== u.role || p.active !== u.active || !!p.mustChange !== !!u.mustChange || p.name !== u.name; }); }
  const save = l => write(KEY, l);
  const find = u => users().find(x => x.user === norm(u));
  const activeAdmins = l => l.filter(x => x.role === 'admin' && x.active).length;

  function session(){
    try { const s = JSON.parse(sget(SKEY)); if (!s || s.exp < Date.now()) return null;
      const u = find(s.user); if (!u || !u.active) return null;   /* removed or disabled since sign-in */
      return {...s, role:u.role, name:u.name, mustChange:!!u.mustChange}; } catch (e) { return null; }
  }
  async function signIn(u, p){
    const a = find(u);
    if (!a) throw new Error(`No account “${norm(u)}”. If it was created recently, an admin needs to publish the accounts (Admin console › Users › Download accounts.js) so other browsers know it.`);
    if (a.hash !== await hashOf(a.user, p, a.salt)) throw new Error('Wrong password. If Chrome filled it in, clear the field and type it.');
    if (!a.active) throw new Error('This account is disabled. Ask the admin team to enable it.');
    const l = users(); l.find(x => x.user === a.user).last = Date.now(); save(l);
    sset(SKEY, JSON.stringify({user:a.user, exp:Date.now() + HOURS * 3600e3}));
    return session();
  }
  const signOut = () => sdel(SKEY);

  async function create({user, name, role, password, mustChange}, by){
    const u = norm(user);
    if (!/^[a-z0-9._-]{3,32}$/.test(u)) throw new Error('Username: 3–32 characters, letters, numbers, dot, dash or underscore.');
    if (!ROLES[role]) throw new Error('Pick a role.');
    checkPw(password);
    const l = users(); if (l.some(x => x.user === u)) throw new Error(`“${u}” already exists.`);
    const salt = newSalt();
    l.push({user:u, name:String(name || '').trim() || u, role, salt, hash:await hashOf(u, password, salt), active:true, mustChange:!!mustChange, created:Date.now(), updated:Date.now(), by});
    save(l); return u;
  }
  function update(u, patch){
    const l = users(), a = l.find(x => x.user === norm(u)); if (!a) throw new Error('No such user.');
    const next = {...a, ...patch};
    if (a.role === 'admin' && a.active && (next.role !== 'admin' || !next.active) && activeAdmins(l) <= 1) throw new Error('Keep at least one active admin.');
    Object.assign(a, patch, {updated:Date.now()}); save(l);
  }
  async function setPassword(u, password, mustChange){
    checkPw(password);
    const l = users(), a = l.find(x => x.user === norm(u)); if (!a) throw new Error('No such user.');
    a.salt = newSalt(); a.hash = await hashOf(a.user, password, a.salt); a.mustChange = !!mustChange; a.updated = Date.now(); save(l);
  }
  function remove(u){
    const l = users(), a = l.find(x => x.user === norm(u)); if (!a) return;
    if (a.role === 'admin' && a.active && activeAdmins(l) <= 1) throw new Error('Keep at least one active admin.');
    save(l.filter(x => x !== a));
  }
  function checkPw(p){ if (String(p || '').length < 8) throw new Error('Password: at least 8 characters.'); }

  window.Auth = {ROLES, persistent:!!store, published:PUB, exportFile, unpublished, users, find, session, signIn, signOut, create, update, setPassword, remove,
    /* The dashboard is not public: every visitor must sign in (any role). */
    requireLogin:true};
})();
