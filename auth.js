/* Accounts and sign-in, shared by admin.html and dashboard.html.
   Proof of concept: accounts live in this browser's localStorage and passwords are
   checked in the browser against a salted SHA-256 hash. Production needs a server-side login. */
(function(){
  const KEY = 'ayp.users', SKEY = 'ayp.session', GKEY = 'ayp.requireLogin', HOURS = 8;
  /* Built-in account the admin team starts with: usertest / admintestpp (legacy unsalted hash). */
  const BOOT = {user:'usertest', name:'Built-in admin', role:'admin', salt:'', hash:'f6933e7a1828aa78b39e28640fc814cb87d27fb5f3ed7e9d5bebe1e4ae4676fc', active:true, created:0, by:'system'};
  const ROLES = {
    admin:  {label:'Admin',        desc:'Everything, including creating and managing user accounts', console:true, users:true},
    editor: {label:'Data manager', desc:'Admin console (sources, mapping, import, sync, publish) but not user accounts', console:true, users:false},
    viewer: {label:'Viewer',       desc:'Dashboard only', console:false, users:false},
  };
  const read = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } };
  const write = (k, v) => localStorage.setItem(k, JSON.stringify(v));
  async function sha256(t){
    const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t));
    return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
  }
  const hashOf = (u, p, salt) => sha256(salt ? `${salt}|${u}:${p}` : `${u}:${p}`);
  const newSalt = () => [...crypto.getRandomValues(new Uint8Array(12))].map(x => x.toString(16).padStart(2, '0')).join('');
  const norm = u => String(u || '').trim().toLowerCase();

  function users(){
    let l = read(KEY, null);
    if (!Array.isArray(l) || !l.length){ l = [BOOT]; write(KEY, l); }
    return l;
  }
  const save = l => write(KEY, l);
  const find = u => users().find(x => x.user === norm(u));
  const activeAdmins = l => l.filter(x => x.role === 'admin' && x.active).length;

  function session(){
    try { const s = JSON.parse(sessionStorage.getItem(SKEY)); if (!s || s.exp < Date.now()) return null;
      const u = find(s.user); if (!u || !u.active) return null;   /* removed or disabled since sign-in */
      return {...s, role:u.role, name:u.name, mustChange:!!u.mustChange}; } catch (e) { return null; }
  }
  async function signIn(u, p){
    if (!window.crypto || !crypto.subtle) throw new Error('This browser cannot check the password here. Open the page over https or localhost.');
    const a = find(u);
    if (!a || a.hash !== await hashOf(a.user, p, a.salt)) throw new Error('Wrong username or password.');
    if (!a.active) throw new Error('This account is disabled. Ask the admin team to enable it.');
    const l = users(); l.find(x => x.user === a.user).last = Date.now(); save(l);
    sessionStorage.setItem(SKEY, JSON.stringify({user:a.user, exp:Date.now() + HOURS * 3600e3}));
    return session();
  }
  const signOut = () => sessionStorage.removeItem(SKEY);

  async function create({user, name, role, password, mustChange}, by){
    const u = norm(user);
    if (!/^[a-z0-9._-]{3,32}$/.test(u)) throw new Error('Username: 3–32 characters, letters, numbers, dot, dash or underscore.');
    if (!ROLES[role]) throw new Error('Pick a role.');
    checkPw(password);
    const l = users(); if (l.some(x => x.user === u)) throw new Error(`“${u}” already exists.`);
    const salt = newSalt();
    l.push({user:u, name:String(name || '').trim() || u, role, salt, hash:await hashOf(u, password, salt), active:true, mustChange:!!mustChange, created:Date.now(), by});
    save(l); return u;
  }
  function update(u, patch){
    const l = users(), a = l.find(x => x.user === norm(u)); if (!a) throw new Error('No such user.');
    const next = {...a, ...patch};
    if (a.role === 'admin' && a.active && (next.role !== 'admin' || !next.active) && activeAdmins(l) <= 1) throw new Error('Keep at least one active admin.');
    Object.assign(a, patch); save(l);
  }
  async function setPassword(u, password, mustChange){
    checkPw(password);
    const l = users(), a = l.find(x => x.user === norm(u)); if (!a) throw new Error('No such user.');
    a.salt = newSalt(); a.hash = await hashOf(a.user, password, a.salt); a.mustChange = !!mustChange; save(l);
  }
  function remove(u){
    const l = users(), a = l.find(x => x.user === norm(u)); if (!a) return;
    if (a.role === 'admin' && a.active && activeAdmins(l) <= 1) throw new Error('Keep at least one active admin.');
    save(l.filter(x => x !== a));
  }
  function checkPw(p){ if (String(p || '').length < 8) throw new Error('Password: at least 8 characters.'); }

  window.Auth = {ROLES, users, find, session, signIn, signOut, create, update, setPassword, remove,
    get requireLogin(){ return read(GKEY, false) === true; }, set requireLogin(v){ write(GKEY, !!v); }};
})();
