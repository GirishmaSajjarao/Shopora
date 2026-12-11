const $=id=>document.getElementById(id), esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));let token=sessionStorage.token||'',role=sessionStorage.role||'',kind='customer';const appRoot=new URL('./',location.href);
const staticUrl=path=>new URL(path.replace(/^\/+/,''),appRoot).href;
let base=location.port==='5173'?'http://localhost:8000':'';
let preview=false;
const deploymentReady=fetch(staticUrl('assets/deployment.json')).then(async response=>{
    if(!response.ok) throw Error('Deployment configuration unavailable');
    const config=await response.json();
    if(config.mode!=='pages')return;
    preview=true;
    if(config.apiOrigin){
        try {
            const url=new URL(config.apiOrigin);
            if(url.protocol!=='https:') throw Error('HTTPS required');
            const response=await fetch(url.origin+'/api/ready',{signal:AbortSignal.timeout(5000)});
            if(response.ok&&(await response.json()).status==='ready'){base=url.origin;preview=false;}
        } catch {}
    }
});
async function previewApi(path,method,body){
    if(path==='products') {
        const response=await fetch(staticUrl('assets/catalogue.json'));
        if(!response.ok)throw Error('The demonstration catalogue could not be loaded.');
        return response.json();
    }
    if(!['cart','wishlist'].includes(path))throw Error('This feature requires a connected backend.');
    const products=await fetchCatalogue();
    const key='shopora-preview-'+path;
    let selected={};
    try { selected=JSON.parse(localStorage.getItem(key))||{}; } catch {}
    if(method==='POST'){
        const product=products.find(item=>item.id===body.pid);
        if(!product||!Number.isInteger(body.qty)||body.qty<0||
            (path==='cart'&&body.qty>Math.min(99,product.stock)))throw Error('Invalid product quantity.');
        if(body.qty)selected[product.id]=body.qty;
        else delete selected[product.id];
        localStorage.setItem(key,JSON.stringify(selected));
        return {ok:true};
    }
    return products.filter(item=>Object.hasOwn(selected,item.id)).map(item=>({...item,qty:selected[item.id]}));
}
async function api(path,method='GET',body,signal){const identity=token;await deploymentReady;if(preview)return previewApi(path,method,body);let r=await fetch(base+'/api/'+path,{method,signal,headers:{'Content-Type':'application/json',Authorization:'Bearer '+identity},body:body===undefined?undefined:JSON.stringify(body)});let d=await r.json();if(identity!==token)throw new DOMException('Account changed','AbortError');if(r.status===401&&identity){closeRegularChat();sessionStorage.removeItem('token');sessionStorage.removeItem('role');token=role='';chrome()}if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:Array.isArray(d.detail)?d.detail.map(item=>item.msg).join(' '):d.detail?.message||'The request could not be completed.');return d}function act(fn){return async(...a)=>{try{$('notice').textContent='';await fn(...a)}catch(e){if(e.name!=='AbortError')$('notice').textContent=e.message}}}function render(s){$('view').innerHTML=s;applyAdminNav()}function money(n){return 'INR '+Number(n).toLocaleString('en-IN')}const assetsReady = fetch(staticUrl('assets/product_images.json')).then(response => {
    if (!response.ok) throw new Error('Image manifest unavailable');
    return response.json();
}).catch(() => ({products:{}, categories:{}}));
let media = {products:{}, categories:{}};
let catalogRequest, catalogCache, searchTimer, suggestionIndex = -1;
const categoryNames = ['Electronics','Mobiles','Laptops','Fashion','Footwear','Home and Kitchen','Beauty','Sports','Books','Grocery','Furniture','Accessories','Toys and Games','Appliances','Office Supplies'];
const cats = categoryNames;
const placeholder = staticUrl('fallback.svg');
const fold = value => String(value ?? '').toLocaleLowerCase();
const imageMarkup = (path, alt, priority=false) => `<img src="${esc(path ? staticUrl(path) : placeholder)}" alt="${esc(alt || '')}" width="320" height="320" ${priority?'fetchpriority="high"':'loading="lazy"'} decoding="async" onerror="this.onerror=null;this.src='${esc(placeholder)}'">`;
function picture(product) {
    const entry = media.products[product.id];
    return imageMarkup(entry?.primary_image, entry?.image_alt || product.name);
}
function fetchCatalogue() {
    if (catalogCache) return Promise.resolve(catalogCache);
    if (!catalogRequest) catalogRequest = api('products').then(rows => catalogCache = rows).finally(() => catalogRequest = null);
    return catalogRequest;
}
const matchesProduct = (p, term) => fold(`${p.name} ${p.description} ${p.category}`).includes(fold(term.trim()));
function savedSearches() {
    try { return JSON.parse(localStorage.getItem('shopora-searches') || '[]'); } catch { return []; }
}
function useSearch(term) {
    term = term.trim();
    if (term) localStorage.setItem('shopora-searches', JSON.stringify([term, ...savedSearches().filter(x => x !== term)].slice(0,5)));
    closeSuggestions();
    home(term);
}
function closeSuggestions() {
    const menu = $('suggestions');
    menu.hidden = true;
    $('globalSearch').setAttribute('aria-expanded','false');
    $('globalSearch').removeAttribute('aria-activedescendant');
}
function showSuggestions() {
    const input = $('globalSearch'), menu = $('suggestions'), term = input.value.trim();
    if (document.activeElement !== input || role === 'admin') return;
    const rows = catalogue.filter(p => matchesProduct(p,term)).slice(0,5);
    const departments = cats.filter(c => term && fold(c).includes(fold(term))).slice(0,3);
    const options = term ? [
        ...departments.map(c => [c, () => home('',c)]),
        ...rows.map(p => [p.name, () => detail(p.id), p]),
    ] : savedSearches().map(q => [q, () => useSearch(q)]);
    menu.innerHTML = '';
    suggestionIndex = -1;
    for (const [label, select, product] of options) {
        const option = document.createElement('button');
        option.type = 'button';
        option.id = 'suggestion-' + menu.children.length;
        option.setAttribute('role','option');
        option.setAttribute('aria-selected','false');
        option.innerHTML = (product ? picture(product) : '') + `<span>${esc(label)}</span>`;
        option.addEventListener('mousedown', event => event.preventDefault());
        option.addEventListener('click', () => { closeSuggestions(); select(); });
        menu.append(option);
    }
    if (!term && options.length) {
        const clear = document.createElement('button');
        clear.type = 'button';
        clear.className = 'secondary';
        clear.textContent = 'Clear recent searches';
        clear.addEventListener('mousedown', event => event.preventDefault());
        clear.addEventListener('click', () => {localStorage.removeItem('shopora-searches');input.focus();showSuggestions();});
        menu.append(clear);
    }
    if (!options.length) menu.innerHTML = `<p>${term?'No matching suggestions':'Search products or departments'}</p>`;
    menu.hidden = false;
    input.setAttribute('aria-expanded','true');
}
function initializeSearch() {
    const input = $('globalSearch');
    input.addEventListener('focus',showSuggestions);
    input.addEventListener('input',() => {clearTimeout(searchTimer);searchTimer=setTimeout(showSuggestions,130);});
    input.addEventListener('blur',event => {if(!$('suggestions').contains(event.relatedTarget))setTimeout(closeSuggestions,100);});
    input.addEventListener('keydown',event => {
        if(event.key === 'Escape') {closeSuggestions(); return;}
        const options = [...$('suggestions').querySelectorAll('[role="option"]')];
        if (!options.length || $('suggestions').hidden) return;
        if(event.key === 'Enter' && suggestionIndex >= 0) {event.preventDefault();options[suggestionIndex].click();return;}
        if (!['ArrowDown','ArrowUp'].includes(event.key)) return;
        event.preventDefault();
        suggestionIndex = (suggestionIndex + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
        options.forEach((option,index) => option.setAttribute('aria-selected',String(index === suggestionIndex)));
        input.setAttribute('aria-activedescendant',options[suggestionIndex].id);
    });
}
const prefersDark = matchMedia('(prefers-color-scheme: dark)');
function applyTheme() {
    document.documentElement.dataset.theme = localStorage.getItem('shopora-theme') || (prefersDark.matches ? 'dark' : 'light');
    const toggle = $('themeToggle');
    if(toggle) toggle.setAttribute('aria-pressed',String(document.documentElement.dataset.theme === 'dark'));
}
function toggleTheme() {
    localStorage.setItem('shopora-theme', document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
    applyTheme();
}
prefersDark.addEventListener('change', applyTheme);
applyTheme();

const icons={user:'<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',cart:'<path d="M2 3h3l3 13h11l3-9H6"/><circle cx="9" cy="21" r="1"/><circle cx="19" cy="21" r="1"/>',heart:'<path d="M20 5a5 5 0 0 0-8 1 5 5 0 0 0-8-1c-4 4 0 9 8 15 8-6 12-11 8-15Z"/>'};const icon=(n)=>`<svg viewBox="0 0 24 24" aria-hidden="true">${icons[n]}</svg>`;function requireLogin(fn){if(preview)return fn();if(!token){auth();return}return fn()}let adminNavHidden=false;
function applyAdminNav() {
    const workspace=$('view').querySelector('.workspace');
    const button=$('adminMenu');
    if(workspace)workspace.classList.toggle('nav-collapsed',adminNavHidden);
    if(button)button.setAttribute('aria-expanded',String(!adminNavHidden));
}
function toggleAdminNav(){adminNavHidden=!adminNavHidden;applyAdminNav();}
function chrome(){document.body.classList.toggle('admin-mode',role==='admin'); $('tools').innerHTML=`${role==='admin'?'<button class="iconbtn admin-menu" id="adminMenu" type="button" aria-controls="adminNavigation" aria-expanded="true" onclick="toggleAdminNav()">Menu</button>':''}<button class="iconbtn" title="Wishlist" aria-label="Wishlist" onclick="requireLogin(showWish)">${icon('heart')}<span id="wishBadge" class="badge" hidden></span></button><button class="iconbtn" title="Cart" aria-label="Cart" onclick="requireLogin(showCart)">${icon('cart')}<span id="cartBadge" class="badge" hidden></span></button><button class="iconbtn theme-button" id="themeToggle" aria-label="Dark theme" onclick="toggleTheme()"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19m0-14-1.5 1.5m-11 11L5 19"/></svg></button><div class="profilewrap"><button class="iconbtn" title="${token?'Profile':'Sign in'}" aria-label="Profile" onclick="profileMenu()">${icon('user')}</button><div class="menu" id="profileMenu" hidden></div></div>`;$('catbar').innerHTML='<button onclick="home()">All departments</button>'+cats.map(c=>`<button onclick="home('', '${c}')">${c}</button>`).join('');applyTheme();updateBadges();applyAdminNav()}function profileMenu(){if(preview){$('notice').textContent='Accounts require a connected backend.';return;}if(!token){auth();return}let m=$('profileMenu');m.hidden=!m.hidden;m.innerHTML=`<small>Signed in · ${esc(role)}</small><button onclick="this.parentElement.hidden=true;profilePage()">My profile</button>${role==='admin'?'<button onclick="this.parentElement.hidden=true;adminPage()">Management workspace</button>':'<button onclick="this.parentElement.hidden=true;showOrders()">My orders</button>'}<button onclick="logout()">Sign out</button>`}const profilePage=act(async()=>{
    if(role==='admin'){await adminPage();return;}
    $('profileMenu').hidden=true;
    await accountPage('profile');
});
const accountTabs=[['profile','Personal information'],['addresses','Saved addresses'],['orders','My orders'],
    ['wishlist','Wishlist'],['returns','Returns and refunds'],['notifications','Notifications'],['history','Recently viewed'],
    ['security','Login and security'],['alerts','Product alerts'],['support','Help and support'],['privacy','Privacy and preferences']];
function accountLayout(tab,body){
    return `<div class="account-layout"><aside class="card account-nav" aria-label="Account navigation"><h2>My account</h2>
    ${accountTabs.map(([key,label])=>`<button class="secondary" ${tab===key?'aria-current="page"':''} onclick="accountPage('${key}')">${label}</button>`).join('')}</aside><div class="account-content">${body}</div></div>`;
}
function accountForm(form){
    return Object.fromEntries(new FormData(form));
}
const accountPage=act(async tab=>{
    if(tab==='orders'){await showOrders();return;}
    if(tab==='wishlist'){await showWish();return;}
    if(tab==='returns'){await refundCenter();return;}
    const response=tab==='profile'||tab==='privacy'?await api('account'):await api('account/'+tab.replace('history','viewed').replace('support','tickets'));
    let body='';
    if(tab==='profile'){
        body=`<h1>Personal information</h1><section class="card"><p>${esc(response.email)} ? Verified</p>
        <p>Member since ${esc(response.created?.slice(0,10)||'date unavailable')}</p>
        ${response.avatar?'<img id="accountAvatar" alt="Your profile photo" width="100" height="100">':''}
        <form class="account-form" onsubmit="event.preventDefault();saveAccount(this)">
          <label>Full name <input name="name" maxlength="100" value="${esc(response.name)}"></label>
          <label>Mobile number <input name="mobile" type="tel" maxlength="24" value="${esc(response.mobile)}"></label><button>Save profile</button>
        </form>
        <form class="account-form" onsubmit="event.preventDefault();uploadAccountAvatar(this)">
          <label>Profile photo <input type="file" name="photo" accept="image/jpeg,image/png,image/webp" required></label><button>Upload photo</button>
        </form></section>`;
    }else if(tab==='addresses'){
        const addressForm=row=>`<form class="account-form" onsubmit="event.preventDefault();saveAddress(this,'${row.id||''}')">
            <label>Label <select name="label">${['Home','Work','Other'].map(label=>`<option ${row.label===label?'selected':''}>${label}</option>`).join('')}</select></label>
            <label>Street address <input name="line" minlength="5" maxlength="300" value="${esc(row.line||'')}" required></label>
            <label>City <input name="city" maxlength="70" value="${esc(row.city||'')}" required></label>
            <label>Postal code <input name="postal" maxlength="16" value="${esc(row.postal||'')}" required></label>
            <label><input name="default" type="checkbox" ${row.default?'checked':''}> Default address</label>
            <button>${row.id?'Save changes':'Add address'}</button>${row.id?`<button type="button" class="secondary" onclick="deleteAddress('${row.id}')">Delete address</button>`:''}
        </form>`;
        body=`<h1>Saved addresses</h1>${response.map(row=>`<details class="card"><summary>${esc(row.label)} ? ${esc(row.city)}${row.default?' ? Default':''}</summary>${addressForm(row)}</details>`).join('')}
            <section class="card"><h2>Add an address</h2>${addressForm({})}</section>`;
    }else if(tab==='notifications'){
        body=`<h1>Notifications</h1><p>${response.unread} unread</p><button onclick="markNotification('')">Mark all as read</button>
        ${response.items.map(item=>`<article class="card"><strong>${esc(item.title)}</strong><p>${esc(item.created.slice(0,10))}${item.read_at?'':' ? Unread'}</p>
        ${item.order_id?`<button class="secondary" onclick="showOrders(${Number(item.order_id)})">View order #${Number(item.order_id)}</button>`:''}
        ${item.read_at?'':`<button class="secondary" onclick="markNotification('${esc(item.id)}')">Mark as read</button>`}</article>`).join('')||'<p>No notifications yet.</p>'}`;
    }else if(tab==='history'){
        body=`<h1>Recently viewed</h1>${response.length?`<button onclick="clearAccountHistory()">Clear history</button><div class="grid catalogue-grid">${response.map(productCard).join('')}</div>`:
             '<p>Nothing saved. You can enable browsing history in Privacy and preferences.</p>'}`;
    }else if(tab==='security'){
        body=`<h1>Login and security</h1><section class="card"><h2>Active sessions</h2><ul>${response.sessions.map(row=>`<li>${esc(row.created)}${row.current?' ? Current session':''}</li>`).join('')}</ul>
        <button class="secondary" onclick="accountSecurity('revoke-others')">Sign out other sessions</button>
        <h2>Recent activity</h2><ul>${response.events.map(row=>`<li>${esc(row.event)} ? ${esc(row.created)}</li>`).join('')}</ul></section>
        <form class="card account-form" onsubmit="event.preventDefault();accountSecurity('password',this)"><h2>Change password</h2>
        <label>Current password <input name="current_password" type="password" autocomplete="current-password" required></label>
        <label>New password <input name="password" type="password" autocomplete="new-password" minlength="12" required></label><button>Change password</button></form>
        <form class="card account-form" onsubmit="event.preventDefault();accountSecurity('email',this)"><h2>Change verified email</h2>
        <label>New email <input name="email" type="email" required></label>
        <label>Current password <input name="current_password" type="password" autocomplete="current-password" required></label><button>Send confirmation</button></form>
        <form class="card account-form" onsubmit="event.preventDefault();accountSecurity('email/verify',this)">
        <label>Confirmation code <input name="code" autocomplete="one-time-code" required></label><button>Verify new address</button></form>`;
    }else if(tab==='alerts'){
        body=`<h1>Product alerts</h1>${response.map(row=>`<article class="card"><strong>${esc(row.name)}</strong><p>${esc(row.kind.replaceAll('_',' '))}</p>
        <button class="secondary" onclick="unsubscribeProduct('${row.id}')">Unsubscribe</button></article>`).join('')||'<p>No product alerts. Subscribe from a product page.</p>'}`;
    }else if(tab==='support'){
        body=`<h1>Help and support</h1><section class="card"><h2>Frequently asked questions</h2>
        <details><summary>How does shipping work?</summary><p>Order history shows simulated delivery updates.</p></details>
        <details><summary>How do I request a return?</summary><p>Open Returns and refunds to check eligibility and submit a request.</p></details>
        <details><summary>Will I be charged?</summary><p>Checkout, payments, and refunds are simulated.</p></details></section>
        <form class="card account-form" onsubmit="event.preventDefault();createSupportTicket(this)"><h2>Contact support</h2>
        <label>Subject <input name="subject" required minlength="3" maxlength="100"></label>
        <label>Message <textarea name="description" required minlength="10" maxlength="1500"></textarea></label><button>Submit ticket</button></form>
        ${response.map(item=>`<article class="card"><h2>${esc(item.subject)}</h2><p>${esc(item.status)} ? ${esc(item.created.slice(0,10))}</p><p>${esc(item.description)}</p>
        ${item.reply?`<p>Support reply: ${esc(item.reply)}</p>`:''}</article>`).join('')}`;
    }else if(tab==='privacy'){
        const prefs=response.preferences;
        body=`<h1>Privacy and preferences</h1><form class="card account-form" onsubmit="event.preventDefault();savePrivacy(this)">
        ${[['history','Save recently viewed products'],['personalization','Personalize product suggestions'],['marketing','Opt in to marketing messages'],['product_alerts','Allow subscribed product alerts']].map(([key,label])=>
          `<label><input name="${key}" type="checkbox" ${prefs[key]?'checked':''}> ${label}</label>`).join('')}
        <label>Theme <select name="theme">${['system','light','dark'].map(theme=>`<option ${theme===prefs.theme?'selected':''}>${theme}</option>`).join('')}</select></label><button>Save preferences</button></form>
        <section class="card"><h2>Manage account data</h2><button onclick="exportAccount()">Download account data</button></section>
        <form class="card account-form" onsubmit="event.preventDefault();requestRemoval(this)"><h2>Account deletion request</h2>
        <label>Type DELETE MY ACCOUNT <input name="confirmation" required></label><button>Request deletion</button></form>`;
    }
    render(accountLayout(tab,body));
    if(tab==='profile'&&response.avatar){
        const img=$('accountAvatar');
        const file=await privateFile('account/avatar');
        if(img?.isConnected){const url=URL.createObjectURL(file);img.onload=()=>URL.revokeObjectURL(url);img.src=url;}
    }
});
const unsubscribeProduct=act(async id=>{await api('account/alerts/'+id,'DELETE');await accountPage('alerts');});
const saveAccount=act(async form=>{await api('account','PUT',accountForm(form));await accountPage('profile');$('notice').textContent='Profile saved';});
const saveAddress=act(async(form,id)=>{
    const data=accountForm(form);
    await api('account/addresses'+(id?'/'+id:''),id?'PUT':'POST',{...data,default:form.elements.default.checked});
    await accountPage('addresses');
});
const deleteAddress=act(async id=>{if(confirm('Delete this saved address?')){await api('account/addresses/'+id,'DELETE');await accountPage('addresses');}});
const markNotification=act(async id=>{await api('account/notifications/'+(id?id+'/':'')+'read','POST');await accountPage('notifications');});
const clearAccountHistory=act(async()=>{await api('account/viewed','DELETE');await accountPage('history');});
const createSupportTicket=act(async form=>{await api('account/tickets','POST',accountForm(form));await accountPage('support');});
const savePrivacy=act(async form=>{
    const data=accountForm(form);
    await api('account/preferences','PUT',{theme:data.theme,history:!!data.history,personalization:!!data.personalization,marketing:!!data.marketing,product_alerts:!!data.product_alerts});
    if(data.theme==='system')localStorage.removeItem('shopora-theme');else localStorage.setItem('shopora-theme',data.theme);
    applyTheme();await accountPage('privacy');
});
const requestRemoval=act(async form=>{await api('account/removal','POST',accountForm(form));form.reset();$('notice').textContent='Account deletion request submitted';});
const accountSecurity=act(async(action,form)=>{
    await api('account/security/'+action,'POST',form?accountForm(form):undefined);
    if(action==='password'||action==='email/verify'){logout();$('notice').textContent='Account updated. Sign in again.';}
    else {await accountPage('security');$('notice').textContent=action==='email'?'Check the new email for a confirmation code.':'Other sessions signed out';}
});
async function privateFile(path,options={}){
    const identity=token;
    const response=await fetch(base+'/api/'+path,{...options,headers:{...options.headers,Authorization:'Bearer '+identity}});
    if(identity!==token)throw new DOMException('Account changed','AbortError');
    if(!response.ok)throw Error('Unable to complete private file request.');
    return response.blob();
}
const uploadAccountAvatar=act(async form=>{
    const file=form.elements.photo.files[0];
    if(!file||file.size>1048576)throw Error('Choose an image up to 1 MiB.');
    await privateFile('account/avatar',{method:'PUT',headers:{'Content-Type':file.type},body:file});
    await accountPage('profile');
});
function downloadBlob(blob,name){
    const url=URL.createObjectURL(blob),link=document.createElement('a');
    link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
const exportAccount=act(async()=>downloadBlob(await privateFile('account/export'),'shopora-account.json'));
const downloadOrderReceipt=act(async id=>downloadBlob(await privateFile('account/orders/'+id+'/receipt'),'shopora-receipt-'+id+'.pdf'));
let catalogue=[],page=1;
function writeCatalogueUrl(values, mode='replaceState') {
    const url = new URL(location.href);
    for (const [key, value] of Object.entries(values)) {
        if (value) url.searchParams.set(key,value);
        else url.searchParams.delete(key);
    }
    url.hash='';
    if (url.href!==location.href) history[mode](null,'',url);
}
function restoreCatalogueUrl() {
    const params=new URLSearchParams(location.search);
    const product=Number(params.get('product'));
    if (Number.isSafeInteger(product)&&product>0) return detail(product,false);
    return home(params.get('q')||'',params.get('department')||'',params);
}
function returnToCatalogue() {
    const params=new URLSearchParams(location.search);
    return home(params.get('q')||'',params.get('department')||'',params,'pushState');
}
const home = act(async(q='',cat='',params=null,mode=params?'replaceState':'pushState') => {
    chrome();
    closeSuggestions();
    page=Math.max(1,Number.parseInt(params?.get('page'),10)||1);
    $('globalSearch').value=q;
    if (!catalogCache) render('<div class="empty" role="status">Loading the catalogue…</div>');
    [catalogue, media] = await Promise.all([fetchCatalogue(), assetsReady]);
    const counts = catalogue.reduce((result,p) => result.set(p.category,(result.get(p.category)||0)+1),new Map());
    const department = [...new Set([...cats, ...counts.keys()])];
    render(`${!q&&!cat?`<section class="hero"><div class="hero-copy"><span class="eyebrow">The Shopora edit</span><h1>Find your next favourite.</h1><p>Explore everyday essentials, personal style and thoughtfully selected tech.</p><button onclick="document.getElementById('browse').scrollIntoView()">Explore the collection &#8594;</button></div><img width="960" height="640" src="${staticUrl('assets/hero.webp')}" srcset="${staticUrl('assets/hero-mobile.webp')} 640w, ${staticUrl('assets/hero.webp')} 1280w" sizes="(max-width: 760px) 92vw, 50vw" fetchpriority="high" alt="Headphones and a laptop in a midnight-blue studio"></section>
    <div class="sectionhead"><h2>Shop by department</h2><small>${counts.size} departments</small></div>
    <div class="categorygrid">${department.map(c=>`<button class="categorytile" data-category="${esc(c)}">${imageMarkup(media.categories[c],'')}<strong>${esc(c)}</strong><small>${counts.get(c)||0} products</small></button>`).join('')}</div>`:`<nav class="crumb" aria-label="Breadcrumb"><button class="secondary" onclick="home()">Home</button> / ${esc(cat||'Search')}</nav>`}
    <div id="browse" class="sectionhead"><h2>${esc(cat || (q ? 'Search results' : 'Discover the collection'))}</h2><small id="count" aria-live="polite"></small></div>
    <div class="filters">
        <label>Department<select id="category"><option value="">All categories</option>${department.map(c=>`<option ${c===cat?'selected':''}>${esc(c)}</option>`).join('')}</select></label>
        <label>Keywords<input id="filterSearch" placeholder="Filter products" value="${esc(q)}"></label>
        <label>Maximum price<select id="price"><option value="">Any price</option><option value="1000">INR 1,000</option><option value="5000">INR 5,000</option><option value="50000">INR 50,000</option></select></label>
        <label>Sort by<select id="sort"><option value="default">Catalogue order</option><option value="asc">Price: low to high</option><option value="desc">Price: high to low</option><option value="new">Newest</option></select></label>
        <label class="check"><input type="checkbox" id="inStock"> In stock only</label>
        <button class="secondary" id="clearFilters">Clear filters</button>
    </div><div id="products" class="grid catalogue-grid"></div><nav id="pages" class="pagination" aria-label="Catalogue pages"></nav>`);
    $('view').querySelectorAll('.categorytile').forEach(control=>control.addEventListener('click',()=>home('',control.dataset.category)));
    if (params) {
        $('price').value=['1000','5000','50000'].includes(params.get('price'))?params.get('price'):'';
        $('sort').value=['asc','desc','new'].includes(params.get('sort'))?params.get('sort'):'default';
        $('inStock').checked=params.get('stock')==='1';
    }
    const refresh = () => {page=1;loadProducts();};
    for (const id of ['category','price','sort','inStock']) $(id).addEventListener('change',refresh);
    $('filterSearch').addEventListener('input',refresh);
    $('clearFilters').addEventListener('click',()=>{for(const id of ['category','price','filterSearch']) $(id).value='';$('sort').value='default';$('inStock').checked=false;refresh();});
    loadProducts(mode);
});
const comparison = new Set();
function updateComparison() {
    const tray = $('compareTray');
    tray.hidden = comparison.size === 0;
    tray.querySelector('strong').textContent = comparison.size + (comparison.size===1?' product selected':' products selected');
    $('view').querySelectorAll('[data-compare]').forEach(button => {
        const selected = comparison.has(Number(button.dataset.compare));
        button.setAttribute('aria-pressed', String(selected));
        button.textContent = selected ? 'Remove from comparison' : 'Compare';
    });
}
function toggleCompare(id) {
    if(comparison.has(id)) comparison.delete(id);
    else if(comparison.size>=4){$('notice').textContent='Compare up to four products';return;}
    else if(comparison.size&&catalogue.find(p=>p.id===id)?.category!==catalogue.find(p=>comparison.has(p.id))?.category){
        $('notice').textContent='Choose products from the same department';return;
    }else comparison.add(id);
    updateComparison();
}
function showComparison() {
    const rows = catalogue.filter(p => comparison.has(p.id));
    if(rows.length<2){$('notice').textContent='Choose at least two products to compare';return;}
    $('compareBody').innerHTML = `<div class="tablewrap"><table><thead><tr><th scope="col">Product</th>${rows.map(p=>`<th scope="col">${esc(p.name)}</th>`).join('')}</tr></thead><tbody>
      <tr><th scope="row">Image</th>${rows.map(p=>`<td>${picture(p)}</td>`).join('')}</tr>
      <tr><th scope="row">Price</th>${rows.map(p=>`<td>${money(p.price)}</td>`).join('')}</tr>
      <tr><th scope="row">Availability</th>${rows.map(p=>`<td>${p.stock?`${p.stock} in stock`:'Out of stock'}</td>`).join('')}</tr>
      <tr><th scope="row">Details</th>${rows.map(p=>`<td>${esc(p.description||'?')}</td>`).join('')}</tr></tbody></table></div>
    ${token&&!preview?`<button class="secondary" onclick="compareSummary(this)" data-ids="${rows.map(row=>row.id).join(',')}">Summarize differences with AI</button><p role="status"></p>`:''}`;
    $('compareDialog').showModal();
}
const compareSummary=act(async button=>{button.disabled=true;try{const result=await api('products/compare','POST',{product_ids:button.dataset.ids.split(',').map(Number)});if(button.isConnected)button.nextElementSibling.textContent=result.summary;}finally{button.disabled=false;}});
function productCard(p) {
    return `<article class="card product">
        <a class="art" href="?product=${p.id}" onclick="event.preventDefault();detail(${p.id})" aria-label="View ${esc(p.name)}">${picture(p)}</a>
        <button class="save" title="Save to wishlist" aria-label="Save to wishlist" onclick="requireLogin(()=>wish(${p.id},1))">&#9825;</button>
        <span class="tag">${esc(p.category)}</span>
        <h3><a href="?product=${p.id}" onclick="event.preventDefault();detail(${p.id})">${esc(p.name)}</a></h3>
        <h2>${money(p.price)}</h2><p class="${p.stock?'ok':'bad'}">${p.stock?'In stock':'Out of stock'}</p>
        <button class="add" ${p.stock?'':'disabled'} onclick="requireLogin(()=>add(${p.id},1))">Add to bag</button>
        <button class="compare-toggle" type="button" data-compare="${p.id}" aria-pressed="false" onclick="toggleCompare(${p.id})">Compare</button>
    </article>`;
}
function loadProducts(mode='replaceState') {
    const keyword = $('filterSearch').value, department=$('category').value, ceiling=Number($('price').value), sort=$('sort').value;
    const rows=catalogue.filter(p=>(!department||department===p.category)&&(!ceiling||p.price<=ceiling)&&(!$('inStock').checked||p.stock>0)&&matchesProduct(p,keyword));
    if(sort==='asc') rows.sort((a,b)=>a.price-b.price);
    if(sort==='desc') rows.sort((a,b)=>b.price-a.price);
    if(sort==='new') rows.sort((a,b)=>b.id-a.id);
    const maximum=Math.max(1,Math.ceil(rows.length/20));
    page=Math.min(page,maximum);
    writeCatalogueUrl({
        product:null, q:keyword, department, price:ceiling || null,
        sort:sort==='default'?null:sort, stock:$('inStock').checked?'1':null,
        page:page>1?page:null
    },mode);
    $('count').textContent=rows.length+' products';
    $('products').innerHTML=rows.slice((page-1)*20,page*20).map(productCard).join('')||'<div class="empty"><h3>No matching products</h3><p>Try another keyword or clear your filters.</p></div>';
    updateComparison();
    $('pages').innerHTML=maximum>1?`<button class="secondary" ${page===1?'disabled':''} onclick="page--;loadProducts()">Previous</button><span>Page ${page} / ${maximum}</span><button class="secondary" ${page===maximum?'disabled':''} onclick="page++;loadProducts()">Next</button>`:'';
}
function readViewedProducts() {
    try {
        const ids=JSON.parse(sessionStorage.getItem('shopora-viewed')||'[]');
        return Array.isArray(ids)?ids.filter(Number.isSafeInteger).slice(0,8):[];
    } catch { return []; }
}
let viewed=readViewedProducts();
const detail = act(async (id, navigate=true) => {
    [catalogue, media] = await Promise.all([fetchCatalogue(), assetsReady]);
    const p=catalogue.find(item=>item.id===id);
    if(!p) {
        await returnToCatalogue();
        $('notice').textContent='This product is unavailable.';
        return;
    }
    if(navigate) writeCatalogueUrl({product:id},'pushState');
    closeSuggestions();
    const entry=media.products[id], gallery=[entry?.primary_image || placeholder,...(entry?.gallery_images || [])];
    let recent=[],suggestions=[];
    if(token&&role==='customer'&&!preview){
        recent=(await api('account/viewed')).filter(item=>item.id!==id).slice(0,4);
        await api('account/viewed/'+id,'POST');
        suggestions=await api('account/recommendations');
    }else if(!token){
        recent=viewed.filter(value=>value!==id).map(value=>catalogue.find(item=>item.id===value)).filter(Boolean).slice(0,4);
        viewed=[id,...viewed.filter(value=>value!==id)].slice(0,8);
        try{sessionStorage.setItem('shopora-viewed',JSON.stringify(viewed));}catch{}
    }
    render(`<nav class="crumb" aria-label="Breadcrumb"><button class="secondary" onclick="returnToCatalogue()">Back to shop</button> / ${esc(p.category)}</nav>
    <div class="detail-grid"><div>
        <button type="button" class="detail-art" id="productZoom" aria-label="Enlarge product image">${imageMarkup(gallery[0],entry?.image_alt || p.name,true)}</button>
        ${gallery.length>1?`<div class="thumbs" aria-label="Product gallery">${gallery.map((src,index)=>`<button type="button" data-angle="${index}" aria-label="View image ${index+1}">${imageMarkup(src,'')}</button>`).join('')}</div>`:''}
        <dialog id="imageDialog" aria-label="Enlarged product image"><form method="dialog"><button type="submit">Close image</button></form><div id="zoomImage"></div></dialog>
    </div><div class="card detail-copy"><span class="tag">${esc(p.category)}</span><h1>${esc(p.name)}</h1><p>${esc(p.description)}</p>
        <p class="price">${money(p.price)}</p><p class="${p.stock?'ok':'bad'}">${p.stock?p.stock+' in stock':'Out of stock'}</p>
        <div class="detail-actions"><label>Quantity<input id="detailQty" type="number" min="1" max="${Math.max(1,Math.min(99,p.stock))}" value="1" ${p.stock?'':'disabled'}></label>
        <button ${p.stock?'':'disabled'} onclick="requireLogin(()=>detailAdd(${p.id}))">Add to bag</button>
        <button class="secondary" ${p.stock?'':'disabled'} onclick="requireLogin(()=>detailAdd(${p.id},true))">Buy now</button>
        <button class="secondary" onclick="requireLogin(()=>wish(${p.id},1))">Save to wishlist</button></div>
        <p><small>${entry?'Illustrative product photography':'Photography unavailable'}</small></p>
        ${!preview?`<button class="secondary" onclick="requireLogin(()=>subscribeProduct(${id},'price_drop'))">Price drop alert</button>
        <button class="secondary" onclick="requireLogin(()=>subscribeProduct(${id},'back_in_stock'))">Back-in-stock alert</button>`:''}
    </div></div>
    ${!preview?`<section class="card" id="productReviews"><h2>Verified reviews</h2><p>Loading reviews?</p></section>`:''}
    <div class="sectionhead"><h2>Explore this department</h2></div><div class="grid catalogue-grid">${catalogue.filter(item=>item.id!==id&&item.category===p.category).slice(0,4).map(productCard).join('')}</div>
    ${suggestions.length?`<div class="sectionhead"><h2>Based on your browsing</h2></div><div class="grid catalogue-grid">${suggestions.map(productCard).join('')}</div>`:''}
    ${recent.length?`<div class="sectionhead"><h2>Recently viewed</h2></div><div class="grid catalogue-grid">${recent.map(productCard).join('')}</div>`:''}`);
    updateComparison();
    if(!preview)showReviews(id);
    let selected=0;
    $('view').querySelectorAll('[data-angle]').forEach(button=>button.addEventListener('click',()=>{selected=Number(button.dataset.angle);$('productZoom').innerHTML=imageMarkup(gallery[selected],entry?.image_alt||p.name,true);}));
    $('productZoom').addEventListener('click',()=>{$('zoomImage').innerHTML=imageMarkup(gallery[selected],entry?.image_alt||p.name,true);$('imageDialog').showModal();});
    window.scrollTo(0,0);
});
const subscribeProduct=act(async(pid,kind)=>{await api('account/alerts/'+pid,'POST',{kind});$('notice').textContent='Product alert subscribed';});
const showReviews=act(async pid=>{
    const slot=$('productReviews');
    const [catalogueReviews,own]=await Promise.all([api('products/'+pid+'/reviews'),role==='customer'&&token?api('account/reviews/'+pid):null]);
    if(!slot?.isConnected)return;
    slot.innerHTML=`<h2>Verified reviews</h2>
    <p>${catalogueReviews.count?`${catalogueReviews.average.toFixed(1)} out of 5 ? ${catalogueReviews.count} verified reviews`:'No verified reviews yet.'}</p>
    ${catalogueReviews.distribution.map(row=>`<p>${row.stars} stars <meter min="0" max="${catalogueReviews.count}" value="${row.count}"></meter> ${row.count}</p>`).join('')}
    ${catalogueReviews.reviews.map(review=>`<article><strong>${review.stars}/5 ? Verified purchase</strong><p>${esc(review.body)}</p></article>`).join('')}
    ${catalogueReviews.count>=3&&token?`<button class="secondary" onclick="summarizeReviews(${pid},this)">Summarize verified reviews</button><p role="status"></p>`:''}
    ${role==='customer'&&token?`<form class="account-form" onsubmit="event.preventDefault();saveReview(${pid},this)">
      <h3>${own?'Edit your review ? '+esc(own.state):'Review your verified purchase'}</h3>
      <label>Rating <select name="stars">${[5,4,3,2,1].map(n=>`<option ${own?.stars===n?'selected':''}>${n}</option>`).join('')}</select></label>
      <label>Review <textarea name="text" minlength="10" maxlength="1500" required>${esc(own?.body||'')}</textarea></label>
      <button>Submit for moderation</button>${own?`<button type="button" class="secondary" onclick="deleteReview(${pid})">Delete my review</button>`:''}</form>`:''}`;
});
const saveReview=act(async(pid,form)=>{const data=accountForm(form);await api('account/reviews/'+pid,'PUT',{stars:Number(data.stars),text:data.text});await showReviews(pid);});
const deleteReview=act(async pid=>{await api('account/reviews/'+pid,'DELETE');await showReviews(pid);});
const summarizeReviews=act(async(pid,button)=>{
    button.disabled=true;
    try{const result=await api('products/'+pid+'/review-summary','POST');button.nextElementSibling.textContent=result.summary||'There are too few reviews to summarize.';}
    finally{button.disabled=false;}
});
const detailAdd=act(async(id,buy=false)=>{
    if(!$('detailQty').reportValidity()) return;
    await api('cart','POST',{pid:id,qty:Number($('detailQty').value)});
    updateBadges();
    if(buy) await showCart();
    else $('notice').textContent='Cart updated';
});
let badgeRequest=0;
async function updateBadges() {
    const request=++badgeRequest;
    if((!token&&!preview)||role==='admin') return;
    try {
        const [cart,wishlist]=await Promise.all([api('cart'),api('wishlist')]);
        if(request!==badgeRequest||(!token&&!preview)||role==='admin')return;
        for (const [id,count] of [['cartBadge',cart.reduce((sum,item)=>sum+item.qty,0)],['wishBadge',wishlist.length]]) {
            const badge=$(id);
            if(badge){badge.textContent=count;badge.hidden=!count;}
        }
    } catch {}
}
const add=act(async(pid,qty)=>{
    await api('cart','POST',{pid,qty});
    $('notice').textContent='Cart updated';updateBadges();
});
const wish=act(async(pid,qty)=>{
    await api('wishlist','POST',{pid,qty});
    $('notice').textContent='Wishlist updated';updateBadges();
});
let otpTimer;
function showOtp() {
    $('otp').hidden=false;
    $('code').focus();
    const until=Date.now()+60000;
    clearInterval(otpTimer);
    function tick() {
        const button=$('resendOtp');
        if (!button) {clearInterval(otpTimer);return;}
        const seconds=Math.max(0,Math.ceil((until-Date.now())/1000));
        button.disabled=!!seconds;
        button.textContent=seconds?'Resend in '+seconds+'s':'Resend verification code';
        if(!seconds)clearInterval(otpTimer);
    }
    tick();otpTimer=setInterval(tick,1000);
}
const auth=()=>{
    chrome();
    render(`<div class="auth-layout"><div class="auth-intro"><h2>Your Shopora account</h2></div><div class="card authcard">
      <h1>Sign in or create an account</h1>
      <form id="accountForm" onsubmit="event.preventDefault();sign(false)">
        <label for="email">Email address</label><input id="email" type="email" required autocomplete="email">
        <label for="pass">Password</label><input id="pass" type="password" required minlength="8" autocomplete="current-password">
        <label><input class="password-choice" type="checkbox" onchange="$('pass').type=this.checked?'text':'password'"> Show password</label>
        <button type="submit">Sign in</button>
        <button type="button" class="secondary" onclick="if($('accountForm').reportValidity())sign(true)">Create account</button>
        <button type="button" class="secondary" id="resendOtp" onclick="resendCode()">Resend verification code</button>
      </form>
      <button type="button" class="secondary" onclick="recoveryPage()">Forgot password?</button>
      <form id="otp" hidden onsubmit="event.preventDefault();verifyCode()">
        <label for="code">6-digit email code</label><input id="code" autocomplete="one-time-code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required>
        <button type="submit">Verify email</button>
      </form></div></div>`);
};
function recoveryPage(){
    render(`<section class="card"><h1>Recover your account</h1><form class="account-form" onsubmit="event.preventDefault();recoverAccount(this)">
      <label>Email <input name="email" type="email" required></label><button>Request recovery code</button></form>
      <form class="account-form" onsubmit="event.preventDefault();resetAccount(this)">
      <label>Email <input name="email" type="email" required></label><label>Recovery code <input name="code" required autocomplete="one-time-code"></label>
      <label>New password <input name="password" type="password" minlength="12" autocomplete="new-password" required></label>
      <button>Reset password</button></form><button class="secondary" onclick="auth()">Back to sign in</button></section>`);
}
const recoverAccount=act(async form=>{await api('account/security/recovery','POST',accountForm(form));$('notice').textContent='If that account is registered, a recovery code will be sent.';});
const resetAccount=act(async form=>{await api('account/security/reset','POST',accountForm(form));auth();$('notice').textContent='Password reset. Sign in with your new password.';});
const sign=act(async register=>{
    const form=$('accountForm'), submit=form.querySelector('[type=submit]');
    submit.disabled=true;
    try {
        const credentials={email:$('email').value,password:$('pass').value};
        if(register) {
            const result=await api('register','POST',credentials);
            if(result.verification_required){showOtp();$('notice').textContent='Verification code sent. Check your inbox.';return;}
        }
        const data=await api('login','POST',credentials);
        closeRegularChat();
        sessionStorage.token=token=data.token;sessionStorage.role=role=data.role;
        chrome();role==='admin'?await adminPage():await home();
    } finally {submit.disabled=false;}
});
const verifyCode=act(async()=>{
    await api('verify-email','POST',{email:$('email').value,code:$('code').value});await sign(false);
});
const resendCode=act(async()=>{
    if(!$('accountForm').reportValidity())return;
    await api('resend-code','POST',{email:$('email').value,password:$('pass').value});
    showOtp();$('notice').textContent='New verification code sent';
});
function tokenSession(value){
    try{
        const encoded=value.split('.')[1].replace(/-/g,'+').replace(/_/g,'/');
        return JSON.parse(atob(encoded)).jti||null;
    }catch{return null;}
}
const accountChannel=typeof BroadcastChannel==='function'?new BroadcastChannel('shopora-account'):null;
accountChannel?.addEventListener('message',event=>{
    if(event.data?.signedOut&&event.data.signedOut===tokenSession(token))logout(false);
});
function logout(notify=true){const identity=token;closeRegularChat();
    const sid=tokenSession(identity);if(notify&&sid)accountChannel?.postMessage({signedOut:sid});if(notify&&identity&&!preview)fetch(base+'/api/account/security/logout',{method:'POST',headers:{Authorization:'Bearer '+identity}}).catch(()=>{});comparison.clear();updateComparison();sessionStorage.removeItem('token');sessionStorage.removeItem('role');token=role='';chrome();home();}
let checkoutItems=[];
const summaryRows = rows => rows.map(p=>`<p>${esc(p.name)} × ${p.qty} · ${money(p.price*p.qty)}</p>`).join('');
const showCart=act(async()=>{
    [checkoutItems, media]=await Promise.all([api('cart'),assetsReady]);
    if(!checkoutItems.length){render('<h1>Your cart</h1><div class="empty"><h2>Your cart is empty</h2><button onclick="home()">Continue shopping</button></div>');return;}
    const total=checkoutItems.reduce((sum,p)=>sum+p.price*p.qty,0);
    render(`<h1>Your cart</h1><div class="bag-layout"><div>
    ${checkoutItems.map(p=>`<div class="card bag-item">${picture(p)}<div><strong>${esc(p.name)}</strong><p>${money(p.price)} each</p>
    <label>Quantity <input aria-label="Quantity for ${esc(p.name)}" type="number" min="0" max="${Math.min(99,p.stock)}" value="${p.qty}" onchange="changeBag(${p.id},this.value)"></label>
    <button class="secondary" onclick="changeBag(${p.id},0)">Remove</button> <button class="secondary" onclick="saveForLater(${p.id})">Save for later</button></div></div>`).join('')}
    </div><section class="card bag-summary"><h2>Order summary</h2><p>Subtotal <strong>${money(total)}</strong></p><p><small>Demo checkout. No real payment is collected.</small></p>${preview?'<p>Checkout requires a connected backend.</p>':'<button onclick="checkoutPage()">Continue to checkout</button>'}</section></div>`);
    updateBadges();
});
const changeBag=act(async(pid,qty)=>{await api('cart','POST',{pid,qty:Number(qty)});await showCart();});
const saveForLater=act(async pid=>{await api('wishlist','POST',{pid,qty:1});await api('cart','POST',{pid,qty:0});await showCart();$('notice').textContent='Moved to your wishlist';});
async function checkoutPage(address=''){
    if(preview){$('notice').textContent='Checkout requires a connected backend.';return;}
    const saved=role==='customer'?await api('account/addresses'):[];
    render(`<h1>Checkout</h1><div class="bag-layout"><form class="card" id="deliveryForm" onsubmit="event.preventDefault();reviewCheckout()">
    <h2>1. Delivery address</h2>${saved.length?`<label>Use saved address <select onchange="$('address').value=this.value"><option value="">Enter a different address</option>${saved.map(row=>`<option value="${esc([row.line,row.city,row.postal].join(', '))}">${esc(row.label)} ? ${esc(row.city)}</option>`).join('')}</select></label>`:''}<label for="address">Address</label><p><textarea id="address" required minlength="5" maxlength="500" autocomplete="street-address" rows="4">${esc(address)}</textarea></p>
    <p>2. Review and simulate payment</p><button type="submit">Review order</button></form><section class="card bag-summary"><h2>Your items</h2>${summaryRows(checkoutItems)}<strong>Total ${money(checkoutItems.reduce((sum,p)=>sum+p.price*p.qty,0))}</strong></section></div>`);
}
let checkoutAddress='', checkoutRequestKey='';
function reviewCheckout(){
    checkoutAddress=$('address').value;
    checkoutRequestKey=crypto.randomUUID();
    render(`<div class="card"><h1>Review your order</h1><h2>Delivery address</h2><p>${esc(checkoutAddress)}</p>${summaryRows(checkoutItems)}
    <label>Pricing <select id="demoPricing" onchange="updateCheckoutQuote()"><option value="standard">Standard</option><option value="demo_offer">Demo discount and tax</option></select></label>
    <label>Coupon code <input id="demoCoupon" maxlength="24" autocomplete="off" onchange="updateCheckoutQuote()"></label>
    <label>Delivery <select id="demoDelivery" onchange="updateCheckoutQuote()"><option value="standard">Standard free delivery</option><option value="express">Demo express delivery</option></select></label>
    <p id="demoBreakdown" aria-live="polite"><strong>Total ${money(checkoutItems.reduce((sum,p)=>sum+p.price*p.qty,0))}</strong></p>
    <p>Demo payment. No card details are required.</p><button onclick="pay(true)">Place simulated order</button>
    <label>Demo payment method <select id="demoMethod"><option value="upi">UPI</option><option value="credit_card">Credit card</option><option value="debit_card">Debit card</option><option value="net_banking">Net banking</option><option value="wallet">Wallet</option><option value="cash_on_delivery">Cash on delivery</option></select></label>
    <button class="secondary" onclick="pay(false)">Simulate payment failure</button><button class="secondary" onclick="checkoutPage(checkoutAddress)">Edit address</button></div>`);
}
const updateCheckoutQuote=act(async()=>{
    const pricing=$('demoPricing').value, delivery=$('demoDelivery').value;
    const coupon=$('demoCoupon').value.trim();
    const quote=await api('checkout/quote?profile='+pricing+'&delivery='+delivery+(coupon?'&coupon='+encodeURIComponent(coupon):''));
    if($('demoPricing')?.value!==pricing||$('demoDelivery')?.value!==delivery||$('demoCoupon')?.value.trim()!==coupon)return;
    const lines=Object.values(quote.lines);
    const sum=key=>lines.reduce((total,line)=>total+line[key],0)/100;
    $('demoBreakdown').textContent='Total '+money(quote.total/100)+' ? Discounts '+money(sum('item_discount')+sum('order_discount'))+' ? Tax '+money(sum('tax'))+' ? Shipping '+money(quote.shipping/100);
});
const pay=act(async success=>{
    const method=$('demoMethod').value;
    const pricing_profile=$('demoPricing').value,delivery_method=$('demoDelivery').value;
    const coupon=$('demoCoupon').value.trim()||null;
    const result=await api('checkout','POST',{address:checkoutAddress,success,method,pricing_profile,delivery_method,coupon,
        idempotency_key:checkoutRequestKey+'-'+[method,pricing_profile,delivery_method,success?'ok':'fail'].join('-')});
    catalogCache=null;updateBadges();
    render(`<div class="card"><h1>Order placed</h1><p>Order #${result.id} · ${money(result.amount_minor/100)}</p><p>Payment was simulated.</p><button onclick="showOrders()">View order history</button> <button class="secondary" onclick="home()">Continue shopping</button></div>`);
});
const showWish=act(async()=>{
    const rows=await api('wishlist');media=await assetsReady;
    render(`<h1>Wishlist</h1>${rows.length?`<div class="grid catalogue-grid">${rows.map(p=>`<article class="card product"><a class="art" href="?product=${p.id}" onclick="event.preventDefault();detail(${p.id})">${picture(p)}</a><h3>${esc(p.name)}</h3><h2>${money(p.price)}</h2><p class="${p.stock?'ok':'bad'}">${p.stock?'In stock':'Out of stock'}</p><button class="add" ${p.stock?'':'disabled'} onclick="add(${p.id},1)">Add to cart</button>${p.saved_price!=null&&p.saved_price!==p.price?`<p>Saved at ${money(p.saved_price)}</p>`:''}<button class="secondary" ${p.stock?'':'disabled'} onclick="moveWish(${p.id})">Move to cart</button><button class="secondary" onclick="removeWish(${p.id})">Remove</button></article>`).join('')}</div>`:'<div class="empty"><h2>No saved products yet</h2><button onclick="home()">Explore Shopora</button></div>'}`);
    updateBadges();
});
const moveWish=act(async id=>{const saved=(await api('cart')).find(row=>row.id===id);await api('cart','POST',{pid:id,qty:(saved?.qty||0)+1});await api('wishlist','POST',{pid:id,qty:0});await showWish();});
const removeWish=act(async id=>{await api('wishlist','POST',{pid:id,qty:0});await showWish();});
function commerceDate(value){
    if(!value)return 'Date unavailable';
    const iso=value.replace(' ','T').replace(/([+-]\d{2})$/,'$1:00');
    const date=new Date(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(iso)?iso:iso+'Z');
    return Number.isNaN(date.getTime())?'Date unavailable':date.toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short'});
}
const showOrders=act(async selected=>{
    render(accountLayout('orders',`<h1>Order history</h1>
      <div id="accountOrderStats" class="report-summary"></div>
      <form id="accountOrderFilters" class="account-filters">
      <label>Search by order or product <input name="q" type="search" maxlength="120"></label>
      <label>Fulfillment <select name="status"><option value="">All statuses</option></select></label>
      <label>Payment <select name="payment"><option value="">All payments</option></select></label>
      <label>From date <input name="start" type="date"></label><label>To date <input name="end" type="date"></label>
      <label>Minimum amount <input type="number" name="minimum" min="0" step="1"></label><label>Maximum amount <input type="number" name="maximum" min="0" step="1"></label>
      <label>Department <select name="department"><option value="">All departments</option>${cats.map(name=>`<option>${esc(name)}</option>`).join('')}</select></label><label>Sort <select name="sort"><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="high">Highest amount</option><option value="low">Lowest amount</option></select></label></form>
      <button class="secondary" onclick="refundCenter('overview')">Returns and refunds</button>
      <div id="accountOrderList" aria-live="polite"></div>
      <nav class="report-toolbar" aria-label="Order pages"><button id="orderPrevious" class="secondary">Previous orders</button>
      <span id="orderPage"></span><button id="orderNext" class="secondary">Next orders</button></nav>
      <dialog id="orderDetails" aria-labelledby="orderDetailsHeading"><form method="dialog"><button class="secondary">Close order</button></form><div id="orderDetailsBody"></div></dialog>`));
    await bindOrderCenter('account');
    if(Number(selected)>0)await openOrderCenterDetail(Number(selected),'account');
});
function orderParams(form){
    return new URLSearchParams([...new FormData(form)].filter(([,value])=>value!==''));
}
function bindOrderCenter(scope){
    const form=$(scope+'OrderFilters'), list=$(scope+'OrderList'), stats=$(scope+'OrderStats');
    const prefix=scope==='admin'?'adminOrder':'order';
    let page=1, timer, revision=0;
    const update=act(async()=>{
        const current=++revision;
        const params=orderParams(form);
        params.set('page',page);
        const result=await api(scope+'/order-center?'+params);
        if(!list.isConnected||revision!==current)return;
        page=result.page;
        const counts=result.counts;
        const sum=predicate=>counts.filter(predicate).reduce((total,row)=>total+row.count,0);
        const finished=['Delivered','Returned','Cancelled','Refunded'];
        stats.innerHTML=[['Total orders',sum(()=>true)],['Active',sum(row=>!finished.includes(row.status))],
            ['Delivered',sum(row=>row.status==='Delivered')],['Cancelled',sum(row=>row.status==='Cancelled')],
            ['Refunded',sum(row=>row.payment_state==='REFUNDED'||row.status==='Refunded')]].map(([label,n])=>`<article class="card"><small>${label}</small><strong>${n}</strong></article>`).join('');
        for(const [field,column] of [['status','status'],['payment','payment_state']]){
            const select=form.elements[field], value=select.value;
            const options=[...new Set(counts.map(row=>row[column]).filter(Boolean))];
            select.options.length=1;
            for(const key of options)select.add(new Option(statusText(key),key));
            select.value=value;
        }
        const action=id=>`<button class="secondary" onclick="openOrderCenterDetail(${id},'${scope}')">Order details</button>`;
        list.innerHTML=scope==='admin'?`<div class="tablewrap"><table><thead><tr><th>Order</th><th>Customer</th><th>Product</th><th>Date</th><th>Total</th><th>Payment</th><th>Fulfillment</th><th>Action</th></tr></thead><tbody>
          ${result.records.map(o=>`<tr><td>#${o.id}</td><td>#${o.customer_id}</td><td>${esc(o.first_product)}</td><td>${esc(commerceDate(o.created))}</td><td>${money(o.captured_minor==null?o.total:o.captured_minor/100)}</td><td>${esc(statusText(o.payment_state||'unrecorded'))}</td><td>${esc(o.status)}</td><td>${action(o.id)}</td></tr>`).join('')||'<tr><td colspan="8">No orders match.</td></tr>'}</tbody></table></div>`:
          result.records.map(o=>`<article class="card order-summary"><h2>Order #${o.id}</h2>
          <p>${esc(o.first_product||'Order items')}${o.products>1?` and ${o.products-1} more`:''} \u00b7 ${money(o.captured_minor==null?o.total:o.captured_minor/100)}</p>
          <p>${esc(commerceDate(o.created))} \u00b7 ${esc(o.status)} \u00b7 ${esc(statusText(o.payment_state||'payment unrecorded'))}</p>${action(o.id)}</article>`).join('')||'<p>No orders match these filters.</p>';
        $(prefix+'Page').textContent=`Page ${page} of ${result.last} \u00b7 ${result.total} orders`;
        $(prefix+'Previous').disabled=page===1;
        $(prefix+'Next').disabled=page===result.last;
    });
    const reset=()=>{clearTimeout(timer);revision++;page=1;timer=setTimeout(()=>{if(list.isConnected)update();},220);};
    form.onsubmit=event=>{event.preventDefault();reset();};
    form.oninput=reset;
    $(prefix+'Previous').onclick=()=>{page--;update();};
    $(prefix+'Next').onclick=()=>{page++;update();};
    return update();
}
let orderDetailRevision=0;
const openOrderCenterDetail=act(async(id,scope)=>{
    const dialog=$('orderDetails'), body=$('orderDetailsBody'), revision=++orderDetailRevision;
    if(!dialog.open)dialog.showModal();
    body.innerHTML='<h2 id="orderDetailsHeading">Loading order</h2>';
    const o=await api(scope+'/order-center/'+id);
    if(!dialog.open||!body.isConnected||revision!==orderDetailRevision)return;
    const items=JSON.parse(o.items);
    const pricing=o.pricing?Object.values(o.pricing.lines):[];
    const discounts=pricing.reduce((sum,line)=>sum+line.item_discount+line.order_discount,0);
    const tax=pricing.reduce((sum,line)=>sum+line.tax,0);
    body.innerHTML=`<h2 id="orderDetailsHeading">Order #${id}</h2><p>${esc(o.status)} \u00b7 ${esc(commerceDate(o.created))}</p>
      <p>Simulated payment and delivery</p><ul>${items.map(item=>`<li>${esc(item.name)} \u00d7 ${item.qty}</li>`).join('')}</ul>
      <p>Delivery address: ${esc(o.address||'Unrecorded')}</p>
      ${o.captured_minor==null?'':`<p>Captured: ${money(o.captured_minor/100)} \u00b7 Refunded: ${money(o.refunded_minor/100)} \u00b7 ${esc(statusText(o.payment_method||'method unrecorded'))}</p>`}
      ${o.pricing?`<p>Discounts ${money(discounts/100)} \u00b7 Taxes ${money(tax/100)} \u00b7 Shipping ${money(o.pricing.shipping/100)}</p>`:''}
      <section><h3>Tracking timeline</h3>${o.tracking.length?`<ol>${o.tracking.map(event=>`<li>${esc(event.status)} \u00b7 ${esc(commerceDate(event.stamp))}</li>`).join('')}</ol>`:'<p>No fulfillment events recorded.</p>'}</section>
      ${o.refunds.length?`<p>Refunds: ${o.refunds.map(row=>esc(row.id+' / '+statusText(row.state))).join(', ')}</p>`:''}
      ${o.replacements.length?`<p>Replacements: ${o.replacements.map(row=>esc(row.id+' / '+statusText(row.state))).join(', ')}</p>`:''}
      ${scope==='admin'?`<label>Update fulfillment <select onchange="setStatus(${id},this.value)"><option disabled selected>Choose status</option>
        ${['Confirmed','Processing','Shipped','Out for Delivery','Delivered','Cancelled','Returned','Refunded'].map(state=>`<option>${state}</option>`).join('')}</select></label>`:`
        ${o.payment_id?`<button class="secondary" onclick="paymentReceipt('${esc(o.payment_id)}')">Payment summary</button>
        <button class="secondary" onclick="downloadOrderReceipt(${id})">Download PDF receipt</button>`:''}
        <button class="secondary" onclick="buyAgain(this)" data-items="${esc(o.items)}">Buy again</button>
        ${o.return_state?`<p>Return: ${esc(o.return_state)}</p>`:''}
        ${['Delivered','Returned'].includes(o.status)&&o.payment_id?`<button onclick="refundCenter('start',${id})">Request a return</button>`:''}
        ${o.status==='Delivered'&&!o.payment_id&&!o.return_state?`<details><summary>Request a return</summary>
        <form class="account-form" onsubmit="event.preventDefault();requestReturn(${id},this)">
        <label>Reason <select name="reason"><option>Damaged</option><option>Wrong item</option><option>No longer needed</option><option>Other</option></select></label>
        <label>Note <textarea name="note" maxlength="500"></textarea></label><button>Send for approval</button></form></details>`:''}`}`;
});
const buyAgain=act(async button=>{
    const current=await api('cart');
    for(const item of JSON.parse(button.dataset.items)){
        const saved=current.find(row=>row.id===item.id);
        await api('cart','POST',{pid:item.id,qty:Math.min(99,(saved?.qty||0)+item.qty)});
    }
    await showCart();
});
const paymentReceipt=act(async id=>{
    const receipt=await api('payments/'+encodeURIComponent(id));
    render(`<section class="card"><h1>Simulated payment receipt</h1><p>${esc(receipt.payment_id)}</p>
      <p>${esc(receipt.payment_state)} · ${esc(receipt.method)} · ${money(receipt.amount_minor/100)}</p>
      <p>Refunded: ${money(receipt.refunded_minor/100)}</p><button onclick="showOrders()">Back to orders</button></section>`);
});
let refundSession='';
let refundTab='overview', refundViewRevision=0;
function returnStep(form,step,validate=false){
    if(validate&&!Array.from(form.querySelectorAll('input[name^=line-]')).some(input=>Number(input.value)>0)){
        form.querySelector('.return-status').textContent='Select at least one item quantity.';
        return;
    }
    form.querySelectorAll('[data-return-step]').forEach(section=>{section.hidden=Number(section.dataset.returnStep)!==step;});
    form.querySelector('.return-step-label').textContent='Step '+step+' of 3';
    form.querySelector('.return-status').textContent='';
}

const refundCenter=act(async(tab,selectedOrder)=>{
    if(tab)refundTab=tab;
    const revision=++refundViewRevision;
    const tabs={overview:'Overview',start:'Start a return',assistant:'AI Refund Assistant',pending:'Pending requests',
        history:'Refund history',replacements:'Replacements',cancellations:'Cancellations',evidence:'Evidence and documents'};
    const pending=row=>['PENDING_APPROVAL','NEEDS_INFORMATION'].includes(row.state);
    const [requests,sessions,replacements,orders,selection]=await Promise.all([
        ['overview','pending','history','cancellations','evidence'].includes(refundTab)?api('refunds'):[],
        refundTab==='assistant'?api('refund-agent/sessions'):[],
        ['overview','replacements'].includes(refundTab)?api('replacements'):[],
        ['start','replacements','cancellations'].includes(refundTab)&&!selectedOrder?api('orders'):[],
        selectedOrder?api('account/order-center/'+selectedOrder):null
    ]);
    if(revision!==refundViewRevision)return;
    if(selection)orders.push(selection);
    const current=sessions.find(item=>item.id===refundSession);
    render(`<h1>Returns and refunds</h1><button class="secondary" onclick="showOrders()">Order history</button>
      <nav class="report-toolbar" aria-label="Returns sections">${Object.entries(tabs).map(([key,label])=>`<button class="secondary" aria-pressed="${refundTab===key}" onclick="refundCenter('${key}')">${label}</button>`).join('')}</nav>
      <section class="report-summary" ${refundTab==='overview'?'':'hidden'}>
        ${[['Requests',requests.length],['Pending approval',requests.filter(x=>x.state==='PENDING_APPROVAL').length],
        ['Needs information',requests.filter(x=>x.state==='NEEDS_INFORMATION').length],['Completed',requests.filter(x=>x.transaction_id).length],
        ['Active replacements',replacements.filter(x=>!['REJECTED','DELIVERED'].includes(x.state)).length]].map(([label,value])=>`<article class="card"><small>${label}</small><strong>${value}</strong></article>`).join('')}</section>
      <section class="card" ${refundTab==='assistant'?'':'hidden'}><h2>Refund assistant</h2><p>Ask about an order, eligibility, or a simulated refund.</p>
      <div id="refundConversation" aria-live="polite">${current?JSON.parse(current.history).map(x=>`<p><b>${esc(x.role)}</b> ${esc(x.content)}</p>`).join(''):''}</div>
      <form onsubmit="event.preventDefault();refundTurn(this)"><label>Your request <input name="message" maxlength="1000" required></label><label><input type="checkbox" name="submit"> Allow a proposal for administrator review</label><button>Send</button></form>
      ${sessions.length?`<label>Saved conversation <select onchange="if(this.value){refundSession=this.value;refundCenter()}"><option value="">Choose a session</option>${sessions.map(x=>`<option value="${esc(x.id)}" ${x.id===refundSession?'selected':''}>${esc(x.updated)} · ${esc(x.state)}</option>`).join('')}</select></label><button class="secondary" onclick="refundSession='';refundCenter()">New conversation</button>`:''}
      </section><section ${['pending','history','cancellations','evidence'].includes(refundTab)?'':'hidden'}><h2>${tabs[refundTab]}</h2>
      <div class="account-filters"><label>Search request, order, or transaction <input id="customerRefundSearch" type="search"></label>
      <label>Status <select id="customerRefundStatus"><option value="">All statuses</option>${[...new Set(requests.map(x=>x.state))].map(value=>`<option value="${esc(value)}">${esc(statusText(value))}</option>`).join('')}</select></label></div>${requests.filter(x=>{
      if(refundTab==='cancellations')return x.reason==='cancel_order';
      if(refundTab==='evidence')return x.evidence?.length||x.state==='NEEDS_INFORMATION';
      return x.reason!=='cancel_order'&&(refundTab==='pending'?pending(x):!pending(x));
      }).map(x=>`<details class="card" data-customer-refund="${esc(x.state)}"><summary>Order #${x.order_id} \u00b7 ${esc(statusText(x.state))} \u00b7 ${money(x.amount_minor/100)} proposed</summary>
      <p>${esc(x.state)} · ${money(x.amount_minor/100)} simulated · ${esc(x.policy)}</p>
      <p>Request ${esc(x.id)}</p>
      <button class="secondary" onclick="refundEmailStatus('${esc(x.id)}',this)">Check email status</button><p aria-live="polite"></p>
      ${x.policy_evidence?.length?`<p>Policy references ${esc(x.policy_evidence.join(', '))}</p>`:''}
      <p>Requested ${esc(commerceDate(x.created))}</p>${x.note?`<p>Customer note: ${esc(x.note)}</p>`:''}
      ${x.state==='NEEDS_INFORMATION'?`<p>${esc(x.information_note||'Upload a new evidence image for review.')}</p>`:''}
      ${['PENDING_APPROVAL','NEEDS_INFORMATION'].includes(x.state)?`<button class="secondary" onclick="cancelRefund('${esc(x.id)}')">Cancel request</button>`:''}
      <details><summary>Calculation</summary>${x.lines.map(line=>`<p>${esc(line.name||'Product #'+line.product_id)} ? ${line.quantity} ? ${money(line.amount_minor/100)}${line.tax===undefined?'':` ? Tax ${money(line.tax/100)} ? Discounts ${money((line.item_discount+line.order_discount)/100)}`}</p>`).join('')}<p>Refundable shipping ${money((x.shipping_minor||0)/100)}</p></details>
      ${['PENDING_APPROVAL','NEEDS_INFORMATION'].includes(x.state)&&['damaged','defective','wrong_item'].includes(x.reason)?`<form onsubmit="event.preventDefault();addEvidence('${esc(x.id)}',this)"><label>Private evidence (JPEG, PNG or WebP, 1 MiB) <input type="file" name="file" accept="image/jpeg,image/png,image/webp" required></label><button>Add evidence</button></form>`:''}
      ${(x.evidence||[]).map((e,i)=>`<button class="secondary" onclick="getEvidence('${esc(x.id)}','${esc(e.id)}')">Download evidence ${i+1}</button>`).join('')}
      ${x.transaction_id?`<p>Simulated transaction: ${esc(x.transaction_id)} \u00b7 ${money(x.amount_minor/100)} executed</p>`:''}</details>`).join('')||'<p>No refund requests.</p>'}
      <nav class="report-toolbar" aria-label="Refund pages"><button id="customerRefundPrevious" class="secondary">Previous requests</button>
      <span id="customerRefundPage" aria-live="polite"></span><button id="customerRefundNext" class="secondary">Next requests</button></nav></section>
      <section ${refundTab==='cancellations'?'':'hidden'}><h2>Cancel before dispatch</h2>
      ${orders.filter(o=>['Order Placed','Confirmed','Processing'].includes(o.status)&&o.payment_id).map(o=>`<article class="card"><h3>Order #${o.id}</h3><button onclick="requestCancellation(${o.id},this)" data-items="${esc(o.items)}">Request cancellation for approval</button></article>`).join('')||'<p>No undispatched orders available.</p>'}
      </section>
      <section ${refundTab==='start'?'':'hidden'}><h2>Start a refund</h2>
      ${orders.filter(o=>o.payment_id&&['Delivered','Returned'].includes(o.status)&&(!selectedOrder||o.id===selectedOrder)).map(o=>`<details class="card" ${o.id===selectedOrder?'open':''}><summary>Refund items from order #${o.id}</summary>
      <form class="account-form" oninput="this.dataset.preview='';this.querySelector('[value=submit]').disabled=true;this.querySelector('.return-calculation').textContent='';this.querySelector('.return-status').textContent=''" onsubmit="event.preventDefault();submitRefund(${o.id},this,event.submitter.value)">
      <p class="return-step-label" aria-live="polite">Step 1 of 3</p>
      <fieldset data-return-step="1"><legend>Select items</legend>
        ${JSON.parse(o.items).map(item=>{
          const recorded=o.returnable?.find(line=>line.product_id===item.id);
          const max=Math.max(0,recorded?.remaining??item.qty);
          return `<label>${esc(item.name)} quantity
            <input name="line-${item.id}" type="number" min="0" max="${max}" value="0" ${max===0?'disabled':''}>
            <small>${item.qty} purchased${recorded?` \u00b7 ${max} remaining`:''}</small></label>`;
        }).join('')}
        <button type="button" onclick="returnStep(this.form,2,true)">Continue to reason</button>
      </fieldset>
      <fieldset data-return-step="2" hidden><legend>Reason and condition</legend>
        <label>Reason <select name="reason"><option value="damaged">Damaged</option><option value="defective">Defective</option><option value="wrong_item">Wrong item</option><option value="missing_item">Missing item</option><option value="change_of_mind">Change of mind</option></select></label>
        <label>Condition <select name="condition"><option value="unknown">Not specified</option><option value="unopened">Unopened</option><option value="opened">Opened</option></select></label>
        <label>Note <textarea name="note" maxlength="500"></textarea></label>
        <button type="button" class="secondary" onclick="returnStep(this.form,1)">Back to items</button>
        <button type="button" onclick="returnStep(this.form,3)">Continue to preview</button>
      </fieldset>
      <fieldset data-return-step="3" hidden><legend>Preview and submit</legend>
        <p>For damage, defect or a wrong item, attach images under the pending request. A review may request additional evidence.</p>
        <button type="button" class="secondary" onclick="returnStep(this.form,2)">Back to reason</button>
        <button value="quote">Preview refund</button><button value="submit" disabled>Send for approval</button>
      </fieldset><div class="return-calculation"></div><p class="return-status" aria-live="polite"></p></form></details>`).join('')||'<p>No delivered orders.</p>'}
    </section><section ${refundTab==='replacements'?'':'hidden'}><h2>Replacements</h2>
      ${orders.filter(o=>o.status==='Delivered').map(o=>`<details class="card"><summary>Request a replacement for order #${o.id}</summary>
        <form onsubmit="event.preventDefault();requestReplacement(${o.id},this)">
          <label>Product <select name="product">${JSON.parse(o.items).map(item=>`<option value="${item.id}">${esc(item.name)}</option>`).join('')}</select></label>
          <label>Quantity <input name="quantity" type="number" min="1" max="99" value="1" required></label>
          <label>Reason <select name="reason"><option value="damaged">Damaged</option><option value="defective">Defective</option><option value="wrong_item">Wrong item</option></select></label>
          <button>Request replacement</button></form></details>`).join('')}
      ${replacements.map(item=>`<article class="card"><h3>Replacement for order #${item.order_id}</h3><p>${esc(item.state)} ? ${esc(item.id)}</p>${item.reference?`<p>Simulated tracking ${esc(item.reference)}</p>`:''}</article>`).join('')||'<p>No replacement requests.</p>'}</section>`);
    const entries=[...document.querySelectorAll('[data-customer-refund]')];
    let page=1;
    const filter=()=>{
        const search=$('customerRefundSearch').value.trim().toLowerCase();
        const status=$('customerRefundStatus').value;
        const matched=entries.filter(row=>(!status||row.dataset.customerRefund===status)&&row.textContent.toLowerCase().includes(search));
        const last=Math.max(1,Math.ceil(matched.length/10));
        page=Math.min(last,Math.max(1,page));
        const visible=new Set(matched.slice((page-1)*10,page*10));
        entries.forEach(row=>{row.hidden=!visible.has(row);});
        $('customerRefundPage').textContent=matched.length?`Page ${page} of ${last}`:'No matching requests';
        $('customerRefundPrevious').disabled=page===1;
        $('customerRefundNext').disabled=page===last;
    };
    $('customerRefundSearch').oninput=$('customerRefundStatus').onchange=()=>{page=1;filter();};
    $('customerRefundPrevious').onclick=()=>{page--;filter();};
    $('customerRefundNext').onclick=()=>{page++;filter();};
    filter();
});
const requestCancellation=act(async(order_id,button)=>{
    const items=JSON.parse(button.dataset.items).map(item=>({product_id:item.id,quantity:item.qty}));
    const key=button.dataset.key||crypto.randomUUID();button.dataset.key=key;
    await api('refunds','POST',{order_id,items,reason:'cancel_order',idempotency_key:key});
    await refundCenter();
});
const submitRefund=act(async(order_id,form,action)=>{
    const data=new FormData(form);
    const items=[...data].filter(([key,value])=>key.startsWith('line-')&&Number(value)>0)
        .map(([key,value])=>({product_id:Number(key.slice(5)),quantity:Number(value)}));
    if(!items.length)throw Error('Select at least one item quantity.');
    const request={order_id,items,reason:data.get('reason'),condition:data.get('condition'),note:data.get('note')||'',idempotency_key:form.dataset.key||crypto.randomUUID()};
    form.dataset.key=request.idempotency_key;
    const signature=JSON.stringify(request);
    const output=form.querySelector('.return-status');
    const submit=form.querySelector('[value=submit]');
    if(action!=='quote'&&form.dataset.preview!==signature)throw Error('Preview the current request before submitting.');
    const result=await api(action==='quote'?'refunds/quote':'refunds','POST',request);
    if(action==='quote'){
        if(!form.isConnected||JSON.stringify([...new FormData(form)])!==JSON.stringify([...data]))return;
        form.dataset.preview=signature;
        submit.disabled=false;
        const discount=result.lines.reduce((sum,line)=>sum+(line.item_discount||0)+(line.order_discount||0),0);
        const tax=result.lines.reduce((sum,line)=>sum+(line.tax||0),0);
        form.querySelector('.return-calculation').textContent=`Discounts ${money(discount/100)} \u00b7 Taxes ${money(tax/100)} \u00b7 ${result.lines.length} eligible item lines`;
        output.textContent=`Estimated simulated refund ${money(result.amount_minor/100)}. Policy ${result.policy}. Shipping ${money((result.shipping_minor||0)/100)}. Administrator approval required.`;
    }else{
        await refundCenter('pending');
        $('notice').textContent=`Refund request ${result.id} submitted for administrator approval.`;
    }
});
const refundEmailStatus=act(async(id,button)=>{
    const states=await api('refunds/'+id+'/notifications');
    button.nextElementSibling.textContent=Object.entries(states).map(([stage,state])=>stage+': '+state).join(' ? ')||'No email status recorded.';
});
const cancelRefund=act(async id=>{await api('refunds/'+id+'/cancel','POST');await refundCenter();});
const addEvidence=act(async(id,form)=>{
    const file=form.elements.file.files[0];
    if(!file||file.size>1048576)throw Error('Choose an image up to 1 MiB.');
    const response=await fetch(base+'/api/refunds/'+id+'/evidence',{method:'POST',
        headers:{Authorization:'Bearer '+token,'Content-Type':file.type},body:file});
    if(!response.ok)throw Error((await response.json()).detail||'Upload failed.');
    await refundCenter();
});
const getEvidence=act(async(id,eid)=>{
    const response=await fetch(base+'/api/refunds/'+id+'/evidence/'+eid,{headers:{Authorization:'Bearer '+token}});
    if(!response.ok)throw Error('Evidence is unavailable.');
    const url=URL.createObjectURL(await response.blob());
    const link=document.createElement('a');link.href=url;link.download='shopora-evidence.jpg';link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
});
const requestReplacement=act(async(order_id,form)=>{
    const data=new FormData(form);
    await api('replacements','POST',{order_id,reason:data.get('reason'),idempotency_key:crypto.randomUUID(),
        items:[{product_id:Number(data.get('product')),quantity:Number(data.get('quantity'))}]});
    await refundCenter();
});
const reviewReplacement=act(async(id,version,action)=>{
    await api('admin/replacements/'+id,'POST',{version,action});await adminPage();
});
const askRefundEvidence=act(async(id,version,form)=>{
    await api('admin/refunds/'+id+'/information','POST',{version,note:new FormData(form).get('reason')});
    await adminPage();
});
function filterRefunds(){
    const query=$('refundSearch').value.trim().toLowerCase(), state=$('refundStatus').value;
    document.querySelectorAll('[data-refund-state]').forEach(card=>{
        card.hidden=Boolean((state&&card.dataset.refundState!==state)||!card.textContent.toLowerCase().includes(query));
    });
}
function refundChart(title,values,format=String,ordered=false){
    const rows=Object.entries(values).sort(ordered?(a,b)=>a[0].localeCompare(b[0]):(a,b)=>b[1]-a[1]);
    const largest=Math.max(1,...rows.map(row=>row[1]));
    return `<section class="card order-chart"><h3>${esc(title)}</h3>${rows.map(([label,value])=>`<div><span>${esc(label.replaceAll('_',' '))}</span><meter min="0" max="${largest}" value="${value}" aria-label="${esc(label)}"></meter><strong>${esc(format(value))}</strong></div>`).join('')||'<p>No data in this period.</p>'}</section>`;
}
const refundTurn=act(async form=>{
    const button=form.querySelector('button');button.disabled=true;
    try{
        const response=await api('refund-agent/turn','POST',{session_id:refundSession||null,message:new FormData(form).get('message'),submit_requested:new FormData(form).has('submit')});
        refundSession=response.session_id;
        await refundCenter();
    }finally{button.disabled=false;}
});
const reviewV2Refund=act(async(id,version,decision,form)=>{
    await api('admin/refunds/'+encodeURIComponent(id),'POST',{decision,version,reason:new FormData(form).get('reason')});
    await adminPage();
});
const requestReturn=act(async(id,form)=>{
    const data=new FormData(form);
    await api('orders/'+id+'/return','POST',{reason:data.get('reason'),note:data.get('note')});
    await showOrders();
});
const reviewReturn=act(async(id,action)=>{
    await api('admin/returns/'+id,'POST',{action});
    await adminPage();
});
const customerDirectory=act(async()=>{
    render(`<h1>Users &amp; Customers</h1><button class="secondary" onclick="adminPage()">Back to administration</button>
      <div class="account-filters"><label>Search customer ID, name or email <input id="directorySearch" type="search" maxlength="120"></label>
      <label>Verification <select id="directoryVerified"><option value="">All customers</option><option value="true">Verified</option><option value="false">Unverified</option></select></label><label>Account state <select id="directorySuspended"><option value="">All accounts</option><option value="false">Active</option><option value="true">Suspended</option></select></label></div>
      <div class="report-toolbar"><button class="secondary" id="directoryExport">Export filtered customer summary</button>
        <button class="secondary" onclick="directoryAnalytics()">Customer analytics</button></div>
      <div id="directorySummary" class="report-summary"></div>
      <div class="tablewrap"><table><thead><tr><th>Customer</th><th>Name</th><th>Verification</th><th>Registered</th><th>Details</th></tr></thead><tbody id="directoryRows"></tbody></table></div>
      <div class="report-toolbar"><button id="directoryPrevious" class="secondary">Previous customers</button><span id="directoryPage" role="status"></span><button id="directoryNext" class="secondary">Next customers</button></div>
      <dialog id="directoryDetail" aria-labelledby="directoryTitle"><form method="dialog"><button class="secondary">Close customer</button></form><div id="directoryDetailBody"></div></dialog>`);
    const target=$('directoryRows');
    let page=1,timer,revision=0;
    const refresh=act(async()=>{
        const request=++revision;
        const query=new URLSearchParams({q:$('directorySearch').value, page});
        if($('directoryVerified').value)query.set('verified',$('directoryVerified').value);
        if($('directorySuspended').value)query.set('suspended',$('directorySuspended').value);
        const data=await api('admin/customer-directory?'+query);
        if(!target.isConnected||request!==revision)return;
        page=data.page;
        const total=data.counts.reduce((sum,row)=>sum+row.count,0);
        const verified=data.counts.find(row=>row.verified)?.count||0;
        $('directorySummary').innerHTML=[['Customers',total],['Verified',verified],['Unverified',total-verified],['Suspended',data.suspended_count]].map(([label,count])=>`<article class="card"><small>${label}</small><strong>${count}</strong></article>`).join('');
        target.innerHTML=data.records.map(row=>`<tr><td>#${row.id}</td><td>${esc(row.name||'Unnamed')}</td><td>${row.verified?'Verified':'Unverified'}${row.suspended?' / Suspended':''}</td><td>${esc(commerceDate(row.created))}</td>
            <td><button class="secondary" onclick="directoryCustomer(${row.id})">Open customer</button></td></tr>`).join('')||'<tr><td colspan="5">No customers match these filters.</td></tr>';
        $('directoryPage').textContent=`Page ${page} of ${data.last} \u00b7 ${data.total} results`;
        $('directoryPrevious').disabled=page===1;
        $('directoryNext').disabled=page===data.last;
    });
    $('directorySearch').oninput=()=>{clearTimeout(timer);revision++;page=1;timer=setTimeout(()=>{if(target.isConnected)refresh();},250);};
    $('directoryVerified').onchange=$('directorySuspended').onchange=()=>{page=1;refresh();};
    $('directoryPrevious').onclick=()=>{page--;refresh();};
    $('directoryNext').onclick=()=>{page++;refresh();};
    $('directoryExport').onclick=act(async()=>{
        const query=new URLSearchParams({q:$('directorySearch').value});
        if($('directoryVerified').value)query.set('verified',$('directoryVerified').value);
        if($('directorySuspended').value)query.set('suspended',$('directorySuspended').value);
        downloadBlob(await privateFile('admin/customer-directory/export?'+query),'shopora-customer-summary.csv');
    });
    await refresh();
});
const directoryAnalytics=act(async()=>{
    const data=await api('admin/customer-directory/analytics');
    const months=Object.fromEntries(data.registrations.map(row=>[row.month,row.count]));
    const purchases=Object.fromEntries(data.order_distribution.map(row=>[String(row.order_count)+' orders',row.count]));
    render(`<h1>Customer analytics</h1><button class="secondary" onclick="customerDirectory()">Back to customer directory</button>
      <div class="suite-grid">${refundChart('Registrations by month',months,String,true)}
      ${refundChart('Customers by order count',purchases)}</div>
      <p>${data.refunds} recorded refund requests \u00b7 ${data.support} support tickets</p>
      <p>Registration trends use accounts with a recorded date.</p>`);
});
const directoryCustomer=act(async id=>{
    const dialog=$('directoryDetail'), body=$('directoryDetailBody');
    if(!dialog.open)dialog.showModal();
    body.innerHTML='<h2 id="directoryTitle">Loading customer</h2>';
    const {customer,orders,refunds,support,activity,audit,financial,replacements}=await api('admin/customer-directory/'+id);
    if(!body.isConnected||!dialog.open)return;
    const section=(label,rows,read)=>`<details><summary>${label} (${rows.length})</summary><ul>${rows.map(row=>`<li>${esc(read(row))}</li>`).join('')}</ul></details>`;
    body.innerHTML=`<h2 id="directoryTitle">Customer #${id}</h2><p>${esc(customer.name||'Unnamed')} \u00b7 ${esc(customer.email)}</p>
      <p>${customer.verified?'Verified':'Unverified'} \u00b7 ${esc(commerceDate(customer.created))}</p>
      <p>Simulated payments captured: ${money(financial.captured_minor/100)} \u00b7 Refunded: ${money(financial.refunded_minor/100)} \u00b7 Net: ${money((financial.captured_minor-financial.refunded_minor)/100)}</p>
      ${section('Recent replacements',replacements,r=>r.id+' / Order #'+r.order_id+' / '+statusText(r.state))}
      ${section('Recent orders',orders,o=>'#'+o.id+' / '+o.status+' / '+money(o.total))}
      ${section('Recent refund requests',refunds,r=>r.id+' / Order #'+r.order_id+' / '+statusText(r.state))}
      ${section('Recent support tickets',support,t=>t.subject+' / '+statusText(t.status))}
      ${section('Security activity',activity,a=>statusText(a.event)+' / '+commerceDate(a.created))}
      ${section('Administrative audit',audit,a=>statusText(a.action)+' / Admin #'+a.reviewer+' / '+a.reason+' / '+commerceDate(a.created))}
      <form class="account-form" id="customerActionForm">
          <label>Action <select name="action" aria-label="Action"><option value="note">Add administrative note</option><option value="revoke">Revoke customer sessions</option>
          ${customer.suspended?'<option value="restore">Restore account</option>':'<option value="suspend">Suspend account and revoke sessions</option>'}</select></label>
          <label>Reason <textarea name="reason" minlength="3" maxlength="500" required></textarea></label>
          <button>Confirm action</button><p id="customerActionStatus" role="status"></p>
      </form>`;
    $('customerActionForm').addEventListener('submit',act(async event=>{
        event.preventDefault();
        const data=Object.fromEntries(new FormData(event.target));
        if(data.action!=='note'&&!confirm(data.action==='suspend'?'Suspend this account and revoke its sessions?':data.action==='restore'?'Restore sign-in for this customer?':'Revoke all current sessions for this customer?'))return;
        const button=event.target.querySelector('button');
        button.disabled=true;
        try{
            await api('admin/customer-directory/'+id+'/actions','POST',data);
            await directoryCustomer(id);
            $('customerActionStatus').textContent='Action recorded.';
        }finally{button.disabled=false;}
    }));
});
const experienceAdmin=act(async()=>{
    const [stats,tickets,reviews,coupons,customers]=await Promise.all(['customer-experience','support','reviews','coupons','customers'].map(path=>api('admin/'+path)));
    render(`<h1>Customer experience</h1><button class="secondary" onclick="adminPage()">Back to administration</button>
    <div class="suite-grid">${Object.entries(stats).map(([label,rows])=>refundChart(label.replaceAll('_',' '),rows,label==='daily_sales_minor'?v=>money(v/100):String,['daily_sales_minor','activity','refund_agent_tokens'].includes(label))).join('')}</div>
    <section class="card"><h2>Customer accounts</h2>${customers.map(row=>`<p>Customer #${row.id} ? ${esc(row.name||'Unnamed')} ? ${row.verified?'Verified':'Verification pending'}${row.removal?' ? Removal '+esc(row.removal):''} ${row.removal==='requested'?`<button class="secondary" onclick="anonymizeCustomer(${row.id})">Review anonymization</button>`:''}</p>`).join('')||'<p>No customer accounts.</p>'}</section>
    <section class="card"><h2>Support tickets</h2>${tickets.map(row=>`<details><summary>${esc(row.subject)} ? ${esc(row.status)}</summary><p>${esc(row.description)}</p>
    <form class="account-form" onsubmit="event.preventDefault();manageSupport('${row.id}',this)">
    <label>Status <select name="status">${['open','in_progress','resolved'].map(state=>`<option ${state===row.status?'selected':''}>${state}</option>`).join('')}</select></label>
    <label>Reply <textarea name="reply" maxlength="1500">${esc(row.reply)}</textarea></label><button>Update ticket</button></form></details>`).join('')||'<p>No tickets.</p>'}</section>
    <section class="card"><h2>Review moderation</h2>${reviews.map(row=>`<article><strong>${esc(row.name)} ? ${row.stars}/5 ? ${esc(row.state)}</strong><p>${esc(row.body)}</p>
    <button onclick="moderateReview(${row.uid},${row.pid},'approved')">Approve</button><button class="secondary" onclick="moderateReview(${row.uid},${row.pid},'rejected')">Reject</button></article>`).join('')||'<p>No reviews.</p>'}</section>
    <section class="card"><h2>Coupons</h2>${coupons.map(row=>`<p>${esc(row.code)} ? ${row.used}/${row.max_uses} used ? ${esc(row.expires)} <button class="secondary" onclick="toggleCoupon(this)" data-coupon="${esc(JSON.stringify(row))}">${row.enabled?'Disable':'Enable'}</button></p>`).join('')}
    <form class="account-form" onsubmit="event.preventDefault();saveCoupon(this)">
    <label>Code <input name="code" required minlength="3" maxlength="24"></label><label>Type <select name="kind"><option value="percent">Percentage</option><option value="fixed">Fixed INR</option></select></label>
    <label>Discount <input name="value" type="number" min="1" required></label><label>Minimum purchase INR <input name="minimum" type="number" min="0" value="0" required></label>
    <label>Expires <input name="expires" type="datetime-local" required></label><label>Uses <input name="max_uses" type="number" min="1" max="5000" required></label>
    <label>Eligible product ID <input name="product_id" type="number" min="1"></label><label>Eligible category <input name="category" maxlength="100"></label><button>Save coupon</button></form></section>`);
});
const anonymizeCustomer=act(async id=>{
    const confirmation=prompt('Type ANONYMIZE REQUESTED ACCOUNT to complete this customer request.');
    if(confirmation!=='ANONYMIZE REQUESTED ACCOUNT')return;
    await api('admin/customers/'+id+'/anonymize','POST',{confirmation});await experienceAdmin();
});
const manageSupport=act(async(id,form)=>{await api('admin/support/'+id,'PUT',accountForm(form));await experienceAdmin();});
const moderateReview=act(async(uid,pid,state)=>{await api('admin/reviews/'+uid+'/'+pid+'/'+state,'PUT');await experienceAdmin();});
const saveCoupon=act(async form=>{
    const data=accountForm(form);
    await api('admin/coupons/'+encodeURIComponent(data.code),'PUT',{kind:data.kind,value:Number(data.value)*(data.kind==='fixed'?100:1),
        minimum_minor:Number(data.minimum)*100,expires:new Date(data.expires).toISOString(),max_uses:Number(data.max_uses),
        product_id:Number(data.product_id)||null,category:data.category||null,enabled:true});
    await experienceAdmin();
});
const toggleCoupon=act(async button=>{const row=JSON.parse(button.dataset.coupon);await api('admin/coupons/'+encodeURIComponent(row.code),'PUT',{...row,enabled:!row.enabled});await experienceAdmin();});
let adminRefundTab='approval';
function openAdminRefundTab(tab){
    adminRefundTab=tab;
    document.querySelectorAll('[data-admin-refund-section]').forEach(node=>{
        node.hidden=!node.dataset.adminRefundSection.split(' ').includes(tab);
    });
    document.querySelectorAll('[data-admin-refund-tab]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.adminRefundTab===tab)));
    filterRefunds();
}
const adminPage=act(async()=>{
    const [data,returns,refunds,toolAudit,replacements,analytics,agentRuns]=await Promise.all([
        api('admin/overview?summary=true'),api('admin/returns'),api('admin/refunds'),api('admin/refund-agent/tools'),
        api('admin/replacements'),api('admin/refund-analytics'),api('admin/refund-agent/runs')]);
    const grouped=data.order_groups.map(row=>[row.status,row.count]);
    const orderCount=grouped.reduce((total,row)=>total+row[1],0);
    const lowStock=data.products.filter(product=>product.stock<5);
    const categories=[...new Set(data.products.map(product=>product.category))].sort();
    render(`<div class="workspace"><aside class="side" id="adminNavigation"><h2>Shopora admin</h2>
        <a href="#admin-overview">Overview</a><a href="#admin-inventory">Inventory</a><a href="#admin-orders">Orders</a><a href="#admin-returns">Returns</a>
        <button onclick="openAssistant('admin')">Admin AI</button><button onclick="customerDirectory()">Users &amp; Customers</button><button onclick="experienceAdmin()">Customer experience</button><button onclick="qaPage()">QA dashboard</button>
        <button onclick="providerStatus()">Provider usage</button><button onclick="logout()">Sign out</button>
    </aside><div><section id="admin-overview"><h1>Administration</h1>
        <div class="grid admin-stats">
            <div class="card">Net simulated sales<h2>${money((data.finances.captured-data.finances.refunded)/100)}</h2></div>
            <div class="card">Captured simulated payments<h2>${money(data.finances.captured/100)}</h2></div>
            <div class="card">Failed simulated payments<h2>${data.finances.failed||0}</h2></div>
            <div class="card">Orders<h2>${orderCount}</h2></div>
            <div class="card">Customers<h2>${data.customers}</h2></div>
            <div class="card">Low-stock products<h2>${lowStock.length}</h2></div>
        </div><div class="card order-chart"><h2>Orders by status</h2>
            ${grouped.map(([name,count])=>`<div><span>${esc(name)}</span><meter aria-label="${esc(name)}" min="0" max="${orderCount}" value="${count}"></meter><strong>${count}</strong></div>`).join('')||'<p>No orders recorded.</p>'}
        </div><section class="card" id="providerstatus" hidden></section>
    </section><section id="admin-inventory"><h2>Inventory</h2><div class="card">
        <input id="pid" type="number" aria-label="Product ID" placeholder="ID (blank for new)">
        <input id="pn" aria-label="Name" placeholder="Name"><input id="pc" aria-label="Category" placeholder="Category">
        <input id="pp" type="number" aria-label="Price" placeholder="Price"><input id="ps" type="number" aria-label="Stock" placeholder="Stock">
        <input id="pd" aria-label="Description" placeholder="Description"><button onclick="saveProduct()">Save product</button>
    </div><div class="card"><label>Department <select id="adminCategory"><option value="">All departments</option>
        ${categories.map(category=>`<option>${esc(category)}</option>`).join('')}</select></label>
        <label><input id="lowStock" type="checkbox"> Low stock only</label>
        <div class="tablewrap"><table><thead><tr><th>Product</th><th>Department</th><th>Price</th><th>Stock</th></tr></thead><tbody id="inventoryRows"></tbody></table></div>
    </div></section><section id="admin-orders"><h2>Orders</h2>
        <div id="adminOrderStats" class="report-summary"></div>
        <form id="adminOrderFilters" class="account-filters">
        <label>Search order ID, product, or customer email <input name="q" type="search" maxlength="120"></label>
        <label>Fulfillment <select name="status"><option value="">All statuses</option></select></label>
        <label>Payment <select name="payment"><option value="">All payments</option></select></label>
        <label>From date <input name="start" type="date"></label><label>To date <input name="end" type="date"></label>
        <label>Minimum amount <input type="number" name="minimum" min="0" step="1"></label><label>Maximum amount <input type="number" name="maximum" min="0" step="1"></label>
      <label>Department <select name="department"><option value="">All departments</option>${cats.map(name=>`<option>${esc(name)}</option>`).join('')}</select></label><label>Sort <select name="sort"><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="high">Highest amount</option><option value="low">Lowest amount</option></select></label></form>
        <button class="secondary" id="adminOrderExport">Export filtered orders</button>
        <div id="adminOrderList" aria-live="polite"></div>
        <nav class="report-toolbar"><button class="secondary" id="adminOrderPrevious">Previous orders</button><span id="adminOrderPage"></span><button class="secondary" id="adminOrderNext">Next orders</button></nav>
        <dialog id="orderDetails" aria-labelledby="orderDetailsHeading"><form method="dialog"><button class="secondary">Close order</button></form><div id="orderDetailsBody"></div></dialog>
    </section><section id="admin-returns"><h2>Refund operations</h2>
      <nav class="report-toolbar" aria-label="Refund operations">${Object.entries({approval:'Approval queue',history:'Refund history',
        cancellations:'Cancellations',replacements:'Replacements',ledger:'Transaction ledger',analytics:'Analytics',agent:'Agent operations',legacy:'Legacy returns'}).map(([tab,label])=>`
        <button class="secondary" data-admin-refund-tab="${tab}" onclick="openAdminRefundTab('${tab}')">${label}</button>`).join('')}</nav>
      <div data-admin-refund-section="approval history cancellations">
      <label>Search refund requests <input id="refundSearch" type="search" oninput="filterRefunds()"></label>
      <label>Refund status <select id="refundStatus" onchange="filterRefunds()"><option value="">All statuses</option>${[...new Set(refunds.map(item=>item.state))].map(state=>`<option value="${esc(state)}">${esc(state)}</option>`).join('')}</select></label></div>
      ${refunds.map(item=>`<details class="card" data-admin-refund-section="${item.reason==='cancel_order'?'cancellations':['PENDING_APPROVAL','NEEDS_INFORMATION'].includes(item.state)?'approval':'history'}" data-refund-state="${esc(item.state)}"><summary>Order #${item.order_id} \u00b7 ${esc(statusText(item.state))} \u00b7 ${money(item.amount_minor/100)}</summary>
      <p>${esc(item.state)} · ${money(item.amount_minor/100)} · ${esc(item.policy)}</p>
      <p>Request ${esc(item.id)} \u00b7 ${esc(commerceDate(item.created))}</p>
      ${(item.evidence||[]).map((file,index)=>`<button class="secondary" onclick="getEvidence('${esc(item.id)}','${esc(file.id)}')">Download evidence ${index+1}</button>`).join('')}
      ${item.note?`<p>Customer note: ${esc(item.note)}</p>`:''}
      <p>${item.lines.map(line=>`Product #${line.product_id} × ${line.quantity}`).join(', ')}</p>
      ${item.risk_flags.length?`<p>Review factors: ${esc(item.risk_flags.join(', '))}</p>`:''}
      ${item.state==='PENDING_APPROVAL'?`<form onsubmit="event.preventDefault();reviewV2Refund('${esc(item.id)}','${esc(item.version)}',event.submitter.value,this)">
        <label>Decision reason <input name="reason" minlength="2" maxlength="240" required></label>
        <button value="approve">Approve exact simulated refund</button><button class="secondary" value="reject">Reject</button>
       ${['damaged','defective','wrong_item'].includes(item.reason)?`<button type="button" class="secondary" onclick="askRefundEvidence('${esc(item.id)}','${esc(item.version)}',this.form)">Request evidence</button>`:''}</form>`:''}</details>`).join('')}
      <div data-admin-refund-section="ledger" class="tablewrap"><table><thead><tr><th>Transaction</th><th>Order</th><th>Amount</th><th>Reviewed</th></tr></thead><tbody>
        ${refunds.filter(row=>row.transaction_id).map(row=>`<tr><td>${esc(row.transaction_id)}</td><td>#${row.order_id}</td><td>${money(row.amount_minor/100)}</td><td>${esc(commerceDate(row.reviewed))}</td></tr>`).join('')||'<tr><td colspan="4">No simulated refund transactions recorded.</td></tr>'}
      </tbody></table></div>
      <div data-admin-refund-section="analytics"><h2>Refund analytics for the last 90 days</h2>
      <section class="card"><p>${analytics.requests} requests ? ${analytics.approval_rate===null?'Approval rate unavailable':Math.round(analytics.approval_rate*100)+'% approved'} ? ${money(analytics.refunded_minor/100)} refunded</p>
      <p>Average review time ${analytics.average_processing_seconds===null?'unavailable':Math.round(analytics.average_processing_seconds/60)+' minutes'}</p></section>
      <div class="suite-grid">${refundChart('Refund reasons',analytics.reasons)}${refundChart('Department distribution',analytics.departments)}${refundChart('Refunded by month',analytics.monthly_minor,value=>money(value/100),true)}</div>
      </div><div data-admin-refund-section="replacements"><h2>Replacement fulfillment</h2>${replacements.map(item=>`<article class="card"><h3>Order #${item.order_id}</h3><p>${esc(item.state)} ? ${esc(item.id)}</p>
      ${(item.state==='REQUESTED'?['approve','reject']:item.state==='APPROVED'?['ship']:item.state==='SHIPPED'?['deliver']:[]).map(action=>`<button onclick="reviewReplacement('${esc(item.id)}','${esc(item.version)}','${action}')">${esc(action)}</button>`).join('')}</article>`).join('')||'<p>No replacement requests.</p>'}
      </div><div data-admin-refund-section="agent"><details class="card"><summary>Agent operations</summary>${agentRuns.map(run=>`<article><h3>${esc(run.state)} ? ${esc(run.id)}</h3><p>${esc(run.metrics.provider)} ? ${esc(run.metrics.model)} ? ${run.metrics.tokens} tokens ? ${run.metrics.latency_ms} ms</p><p>${esc(run.metrics.tools.map(tool=>tool.tool+' '+tool.outcome).join(' ? '))}</p>${run.metrics.citations.length?`<p>${esc(run.metrics.citations.join(', '))}</p>`:''}${run.metrics.error?`<p>${esc(run.metrics.error)}</p>`:''}</article>`).join('')||'<p>No agent runs recorded.</p>'}</details>
      <details class="card"><summary>Agent tool audit</summary>${toolAudit.map(event=>`<p>${esc(event.tool)} · ${esc(event.outcome)} · ${event.latency_ms} ms</p>`).join('')||'<p>No tool calls recorded.</p>'}</details>
      </div><div data-admin-refund-section="legacy">${returns.map(item=>`<article class="card"><h3>Order #${item.order_id}</h3>
      <p>${esc(item.reason)} ? ${esc(item.state)} ? ${money(item.total)}</p>
      ${item.note?`<p>${esc(item.note)}</p>`:''}
      ${item.state==='pending'?`<div class="suite-actions">
        <button onclick="reviewReturn(${item.order_id},'approve')">Approve simulated refund</button>
        <button class="secondary" onclick="reviewReturn(${item.order_id},'decline')">Decline return</button>
      </div>`:item.state==='refunded'?`<p>Simulated refund: ${money(item.refund_amount)}</p>`:''}</article>`).join('')||'<p>No return requests.</p>'}</div>
    </section></div></div>`);
    bindOrderCenter('admin');
    $('adminOrderExport').onclick=act(async()=>{
        const query=orderParams($('adminOrderFilters'));
        downloadBlob(await privateFile('admin/order-center/export?'+query),'shopora-order-summary.csv');
    });
    openAdminRefundTab(adminRefundTab);
    const filterInventory=()=>{
        const category=$('adminCategory').value;
        const low=$('lowStock').checked;
        $('inventoryRows').innerHTML=data.products.filter(product=>(!category||product.category===category)&&(!low||product.stock<5))
            .map(product=>`<tr><td>#${product.id} ${esc(product.name)}</td><td>${esc(product.category)}</td><td>${money(product.price)}</td><td>${product.stock}</td></tr>`)
            .join('')||'<tr><td colspan="4">No products match these filters.</td></tr>';
    };
    $('adminCategory').addEventListener('change',filterInventory);
    $('lowStock').addEventListener('change',filterInventory);
    filterInventory();
});
const providerStatus=act(async()=>{
    const data=await api('admin/llm-usage');
    const section=$('providerstatus');
    if(!section)return;
    section.hidden=false;
    section.innerHTML=`<h2>Provider usage</h2><p>${data.requests} requests ? ${data.tokens} tokens ? ${data.errors} errors since backend startup</p><button onclick="llmCheck()">Check AI provider</button>`;
    section.scrollIntoView({block:'nearest'});
});
const saveProduct=act(async()=>{let id=$('pid').value;await api('admin/products'+(id?'/'+id:''),id?'PUT':'POST',{name:$('pn').value,category:$('pc').value,price:Number($('pp').value),stock:Number($('ps').value),description:$('pd').value});catalogCache=null;await adminPage()});const setStatus=act(async(id,status)=>{await api('admin/orders/'+id,'PUT',{status});await adminPage()});const llmCheck=act(async()=>{$('notice').textContent=JSON.stringify(await api('admin/llm-check','POST'))});const qaSuites=[
    ['smoke','Smoke tests','Checks catalogue integrity and customer/admin access.','Run smoke checks','smoke'],
    ['api','API regression','25 HTTP checks for shopping and access control.','Run 25 API regression tests','regression'],
    ['llm','Live AI assertions','Batch checks for pricing, stock and refusals. Uses provider quota.','Run live AI batch','heuristic'],
    ['promptfoo-offline','Promptfoo offline','Six real CLI checks using synthetic answers without live AI requests.','Promptfoo (6 offline checks)','promptfoo'],
    ['promptfoo','Promptfoo live','Four deterministic checks over live AI responses.','Promptfoo (4 live cases)','promptfoo'],
    ['deepeval','DeepEval','Answer relevancy and faithfulness with a live AI judge.','Run DeepEval','deepeval'],
    ['ragas','Ragas','Faithfulness against the context supplied to the model.','Run Ragas','ragas'],
    ['browser','Playwright','Browser checks for shopping, account flows and admin access.','Run 12 Playwright browser tests','playwright'],
    ['pytest','Pytest','Isolated backend tests using a disposable database.','Run offline Pytest integration tests','pytest']
];
function resultStatus(test) {
    return test.status || (String(test.actual||'').startsWith('Provider error:')?'provider_error':test.passed?'passed':'failed');
}
const statusText=value=>String(value).replaceAll('_',' ');
function reportRows(record,keyword,status,sort) {
    let checks=record.data.checks.filter(test=>(!status||resultStatus(test)===status)&&fold([test.name,test.actual,test.expected,test.metric,test.reason].join(' ')).includes(fold(keyword)));
    if(sort==='latency')checks=[...checks].sort((a,b)=>(b.latency_ms||0)-(a.latency_ms||0));
    if(sort==='score')checks=[...checks].sort((a,b)=>(b.score??-1)-(a.score??-1));
    return checks.map(test=>`<tr><td>${esc(test.name)}</td><td>${esc(test.metric||'—')}${test.score!=null?`<br><small>${esc(test.score)} / threshold ${esc(test.threshold??'—')}</small>`:''}</td>
    <td><span class="qa-status ${test.passed?'ok':'bad'}">${esc(statusText(resultStatus(test)))}</span></td>
    <td>${test.latency_ms??'—'}${test.tokens!=null?`<br><small>${esc(test.tokens)} tokens</small>`:''}</td><td><details><summary>View details</summary><p><b>Expected</b><br>${esc(test.expected||'—')}</p><p><b>Actual</b><br>${esc(test.actual||'—')}</p>${test.reason?`<p><b>Reason</b><br>${esc(test.reason)}</p>`:''}
    <button class="secondary copy-actual" type="button" data-actual="${esc(test.actual||'')}">Copy response</button></details></td></tr>`).join('');
}
let remoteQueueTimer,remoteQueueActive=false;
function workerQueueRows(jobs,records){
    const date=value=>value?new Date(value*1000).toLocaleString():'?';
    return jobs.map(job=>{
        return `<article><p><strong>${esc(job.framework)} ? ${esc(statusText(job.state))}</strong> ? ${esc(job.metric)}${job.error?' ? '+esc(job.error):''}</p>
          <p><code>${esc(job.id)}</code> ? Submitted ${esc(date(job.created))} ? Started ${esc(date(job.started))} ? Completed ${esc(date(job.finished))} ? Attempts ${job.attempts}${job.state==='running'&&job.heartbeat?' ? Worker heartbeat '+esc(date(job.heartbeat)):''}</p>
          ${/^\d+$/.test(job.execution_id)?`<a href="https://github.com/GirishmaSajjarao/Shopora/actions/runs/${job.execution_id}">GitHub workflow</a>`:''}
          ${job.run_id?`<button class="secondary" onclick="openQaReport(${job.run_id})">View report</button>`:''}</article>`;
    }).join('')||'<p>No worker jobs yet.</p>';
}
async function pollWorkerQueue(records){
    clearTimeout(remoteQueueTimer);
    const container=$('remoteJobStatus');
    if(!container)return;
    try{
        const {jobs}=await api('admin/qa/evaluations');
        if(!container.isConnected)return;
        container.innerHTML=workerQueueRows(jobs,records);
        const active=jobs.some(job=>['queued','running'].includes(job.state));
        if(remoteQueueActive&&!active){remoteQueueActive=false;await qaPage();return;}
        remoteQueueActive=active;
        if(active)remoteQueueTimer=setTimeout(()=>pollWorkerQueue(records),5000);
    }catch(error){
        if(error.name!=='AbortError'&&container.isConnected)container.textContent=error.message;
    }
}
const queueSuite=act(async(button,suite)=>{
    if(button.disabled)return;
    button.disabled=true;
    try{
        let payload={framework:suite};
        if(suite==='deepeval'||suite==='ragas'){
            if($('workerFramework').value!==suite){
                $('workerFramework').value=suite;
                $('workerFramework').dispatchEvent(new Event('change'));
            }
            if(!$('workerEvaluation').reportValidity())return;
            payload={...payload,metric:$('workerMetric').value,dataset:$('workerDataset').value,
                     offset:Number($('workerOffset').value)-1,limit:Number($('workerLimit').value)};
        }
        if(['deepeval','ragas','promptfoo'].includes(suite)&&!confirm('Queue '+suite+'? Some evaluations use live provider quota.'))return;
        const result=await api('admin/qa/evaluations','POST',payload);
        $('notice').textContent='Queued evaluation '+result.id;
        await qaPage();
    }finally{if(button.isConnected)button.disabled=false;}
});
const qaPage=act(async()=>{
    const [provider,capabilities,evaluations]=await Promise.all([
        api('admin/llm-usage'),api('admin/qa/capabilities'),api('admin/qa/evaluations')
    ]);
    render(`<div class="workspace"><aside class="side" id="adminNavigation"><h2>Quality Lab</h2><button onclick="adminPage()">Overview</button><button onclick="$('evaluation-history').focus();$('evaluation-history').scrollIntoView()">Test history</button><a href="#evaluation-history">Reports</a><button onclick="llmCheck()">Provider check</button><button onclick="logout()">Sign out</button></aside>
    <div class="qa-content"><header class="qa-header"><div><h1>Quality assurance</h1><p>Evaluation results, execution history and AI provider usage.</p></div></header>
    <section class="card"><h2>DeepEval and Ragas</h2>
    <p>${evaluations.execution==='github_actions'?'GitHub Actions worker':'Local evaluation worker'} ? ${esc(evaluations.provider)} ? ${esc(evaluations.model)}</p>
    <p>${evaluations.execution==='github_actions'?(evaluations.dispatch_configured?'Dispatch is attempted on submission. Hourly pickup is the fallback.':'Jobs are picked up by the hourly schedule. GitHub may delay scheduled runs.'):'Start the optional local worker to process queued evaluations.'}</p>
    <form class="qa-batch" id="workerEvaluation">
        <label>Framework <select id="workerFramework">${Object.entries(evaluations.frameworks).map(([key,value])=>`<option value="${esc(key)}">${esc(key==='deepeval'?'DeepEval':'Ragas')} ${esc(value.version)}</option>`).join('')}</select></label>
        <label>Dataset <select id="workerDataset">${Object.entries(evaluations.datasets).map(([key,value])=>`<option value="${esc(key)}">${esc(key)} (${value} cases)</option>`).join('')}</select></label>
        <label>Metric <select id="workerMetric"></select></label>
        <label>First case <input id="workerOffset" type="number" min="1" value="1" required></label>
        <label>Cases <input id="workerLimit" type="number" min="1" max="3" value="1" required></label>
        <button>Queue evaluation</button><button class="secondary" type="button" onclick="qaPage()">Refresh</button>
    </form><p id="workerMetricDefinition"></p>
    </section>
    <h2>Evaluation suites</h2><div class="suite-grid">
    ${qaSuites.map(([key,name,description,label,match])=>{
        const execution=capabilities.execution_by_suite?.[key]||'unavailable';
        const unavailable=execution==='unavailable';
        const worker=execution==='github_actions'||execution==='local_worker';
        const location={direct:'Direct execution',github_actions:'Cloud execution',local_worker:'Local worker',unavailable:'Unavailable'}[execution];
        return `<section class="card"><h3>${esc(name)}</h3><p>${esc(description)}</p>
        ${key==='llm'?'<div class="qa-batch"><label>Batch size <select id="llmLimit"><option>5</option><option>10</option><option>15</option><option>30</option></select></label><label>Start at <input id="llmStart" type="number" min="1" max="30" value="1"></label></div>':''}
        <small>${esc(location)}</small>
        <div class="suite-actions"><button ${unavailable?'disabled ':''}${key==='smoke'?'id="run" onclick="runQA()"':worker?`onclick="queueSuite(this,'${key}')"`:`onclick="startSuite('${key}')"`}>${esc(label)}</button><button class="secondary" onclick="reportFramework('${key}')">Browse reports</button></div></section>`;
    }).join('')}</div>
    <div class="sectionhead"><h2>Evaluation queue</h2><button class="secondary" onclick="qaPage()">Refresh progress</button></div>
    <section class="card"><h3>Worker jobs</h3><div id="remoteJobStatus" aria-live="polite">${workerQueueRows(evaluations.jobs,[])}</div>
    <h3>Direct jobs</h3><div id="jobstatus" aria-live="polite"></div></section>
    <section id="evaluation-history" tabindex="-1">
      <div class="sectionhead"><h2>Evaluation Report Center</h2></div>
      <p>AI provider usage: ${provider.requests} requests ? ${provider.tokens} tokens since startup.</p>
      <div id="reportCenter"></div>
    </section></div></div>`);
    const updateWorkerDefinition=()=>{
        const metric=evaluations.frameworks[$('workerFramework').value].metrics.find(item=>item.id===$('workerMetric').value);
        $('workerMetricDefinition').textContent=metric?metric.definition+(metric.embeddings?' Requires local FastEmbed embeddings.':''):'';
    };
    const updateWorkerMetric=()=>{
        const metrics=evaluations.frameworks[$('workerFramework').value].metrics.filter(item=>!item.refunds_only||$('workerDataset').value==='refunds');
        $('workerMetric').innerHTML=metrics.map(item=>`<option value="${esc(item.id)}">${esc(item.name)}</option>`).join('');
        $('workerOffset').max=evaluations.datasets[$('workerDataset').value];
        updateWorkerDefinition();
    };
    $('workerFramework').addEventListener('change',updateWorkerMetric);
    $('workerDataset').addEventListener('change',updateWorkerMetric);
    $('workerMetric').addEventListener('change',updateWorkerDefinition);
    $('workerEvaluation').addEventListener('submit',event=>{
        event.preventDefault();
        queueSuite(event.submitter,$('workerFramework').value);
    });
    remoteQueueActive=evaluations.jobs.some(job=>['queued','running'].includes(job.state));
    if(remoteQueueActive)pollWorkerQueue([]);
    updateWorkerMetric();
    $('view').addEventListener('click',copyQaResult);
    mountReportCenter(capabilities);
    await refreshJobs();
});
function copyQaResult(event){
    const copy=event.target.closest('.copy-actual');
    if(copy)navigator.clipboard.writeText(copy.dataset.actual).then(()=>$('notice').textContent='Response copied',()=>$('notice').textContent='Copy unavailable');
}
let jobTimer, lastActive=false;const refreshJobs=act(async()=>{if(!$('jobstatus'))return;let jobs=await api('admin/qa/jobs/status');if(!$('jobstatus'))return;$('jobstatus').innerHTML=jobs.slice(0,4).map(j=>`<p><b>${esc(j.suite.toUpperCase())}</b> · ${esc(j.status)} · ${j.completed}/${j.total} ${j.run_id?`<button class="secondary" onclick="openQaReport(${j.run_id})">View report #${j.run_id}</button>`:''} ${esc(j.error||'')} ${j.eta_ms!=null?' ? about '+Math.ceil(j.eta_ms/1000)+'s left':''} ${['queued','running'].includes(j.status)?`<button class="secondary" onclick="cancelJob('${esc(j.id)}')">Cancel</button>`:''}</p><progress value="${j.completed}" max="${j.total||1}"></progress>`).join('')||'No advanced runs yet.';clearTimeout(jobTimer);let active=jobs.some(j=>['queued','running','cancel_requested'].includes(j.status));if(active){lastActive=true;jobTimer=setTimeout(refreshJobs,2500)}else if(lastActive){lastActive=false;await qaPage()}});const cancelJob=act(async id=>{await api('admin/qa/jobs/'+encodeURIComponent(id)+'/cancel','POST');await refreshJobs()});const startSuite=act(async(s)=>{let query='';if(['deepeval','ragas','promptfoo'].includes(s)&&!confirm('Run '+s+'? This uses live AI requests; model judges can require several calls per case.'))return;if(s==='llm'){let n=Number($('llmLimit').value),offset=Number($('llmStart').value)-1;if(!Number.isInteger(offset)||offset<0||offset>=30)throw Error('Choose a starting test from 1 to 30');if(!confirm('Run up to '+n+' live AI requests? This uses API quota.'))return;query='?offset='+offset+'&limit='+n}await api('admin/qa/jobs/'+s+query,'POST');await refreshJobs()});const runQA=act(async()=>{$('run').disabled=true;try{await api('admin/qa','POST');await qaPage()}finally{if($('run'))$('run').disabled=false}});const downloadReport=act(async(id,fmt)=>{let r=await fetch(base+'/api/admin/qa/'+id+'/export/'+fmt,{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('Report download failed');let url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download=r.headers.get('Content-Disposition')?.match(/filename="([a-z0-9_.-]+)"/i)?.[1]||`shopora-qa-${id}.${fmt}`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});const chatPrompts=['Find laptops under INR 60,000','Compare available smartphones','Find a gift under INR 2,000','Show available wireless headphones','Help me track my order'];
let activeChat=null;
function closeRegularChat(){
    const old=activeChat;
    activeChat=null;
    if(old){
        old.controller.abort();
        if(old.id)fetch(base+'/api/chat/'+old.kind+'/sessions/'+old.id,{
            method:'DELETE',headers:{Authorization:'Bearer '+old.identity}
        }).catch(()=>{});
    }
    const panel=$('chat');
    panel.hidden=true;
    panel.replaceChildren();
}
const chatOpen=act(async k=>{
    closeRegularChat();
    const chat={identity:token,kind:k,controller:new AbortController(),id:null,busy:false,lastQuestion:'',lastAnswer:'',sources:[]};
    activeChat=chat;
    const panel=$('chat');
    panel.hidden=false;
    panel.setAttribute('aria-label',k==='admin'?'Administrator assistant':'Shopping assistant');
    panel.innerHTML=`<div class="chat-head"><h2>${k==='admin'?'Admin assistant':'Shopora assistant'}</h2>
    <button type="button" aria-label="Toggle assistant size" onclick="$('chat').classList.toggle('chat-expanded')">Resize</button>
    <button type="button" aria-label="Close assistant" onclick="closeRegularChat()">?</button></div>
    <div class="chat-actions"><button class="secondary" onclick="openAssistant(activeChat.kind)">New Chat</button>
    <button class="secondary" onclick="openAssistant(activeChat.kind)">Clear Conversation</button></div>
    <div id="chatlog" role="log" aria-live="polite"><h3>How can I help?</h3>
    <p>${k==='admin'?'Ask about stock, orders or QA activity.':'Ask for recommendations based on the Shopora catalogue.'}</p>
    ${k==='customer'?'<div class="chat-prompts"></div>':''}</div><div id="chatSources" class="chat-sources"></div><div id="chatActions" class="chat-actions"></div>
    <small id="chatStatus" role="status">Opening conversation?</small>
    <form class="chat-form" onsubmit="event.preventDefault();sendChat()"><input id="question" aria-label="Message" placeholder="Ask a question" maxlength="2000" required><button id="sendQuestion" type="submit" disabled>Send</button></form>`;
    const prompts=panel.querySelector('.chat-prompts');
    if(prompts)for(const prompt of chatPrompts){
        const button=document.createElement('button');
        button.type='button';
        button.className='secondary';
        button.textContent=prompt;
        button.addEventListener('click',()=>{if(activeChat===chat){$('question').value=prompt;$('question').focus();}});
        prompts.append(button);
    }
    try{
        const session=await api('chat/'+k+'/sessions','POST',undefined,chat.controller.signal);
        if(activeChat!==chat)return;
        chat.id=session.session_id;
        $('chatStatus').textContent='';
        $('sendQuestion').disabled=false;
        $('question').focus();
    }catch(error){
        if(activeChat===chat)$('chatStatus').textContent=error.message;
    }
});
document.addEventListener('keydown',event=>{
    if(event.key==='Escape'&&activeChat)closeRegularChat();
});
window.addEventListener('pagehide',closeRegularChat);
function safeAssistantMarkup(value) {
    return esc(value)
        .replace(/`([^`\n]+)`/g,'<code>$1</code>')
        .replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>');
}
function openAssistant(k){return chatOpen(k);}
function renderChatActions(chat) {
    $('chatSources').innerHTML=chat.sources.map(p=>`<div class="card chat-product"><button class="secondary" onclick="closeRegularChat();detail(${Number(p.id)})">${esc(p.name)}</button><strong>${money(p.price)}</strong></div>`).join('');
    $('chatActions').innerHTML=chat.lastAnswer?'<button type="button" class="secondary" onclick="copyChat()">Copy response</button>':'';
}
async function copyChat(){
    const chat=activeChat;
    if(!chat)return;
    try{await navigator.clipboard.writeText(chat.lastAnswer);if(activeChat===chat)$('chatStatus').textContent='Response copied';}
    catch{if(activeChat===chat)$('chatStatus').textContent='Copy unavailable';}
}
async function sendChat() {
    const chat=activeChat,input=$('question'),text=input?.value.trim();
    if(!chat?.id||chat.busy||!text)return;
    chat.busy=true;
    $('sendQuestion').disabled=true;
    $('chatStatus').textContent='Assistant is preparing a response?';
    try{
        const result=await api('chat/'+chat.kind,'POST',{question:text,session_id:chat.id},chat.controller.signal);
        if(activeChat!==chat||chat.identity!==token)return;
        $('chatlog').insertAdjacentHTML('beforeend',`<p><b>You</b><br>${esc(text)}</p><p><b>Assistant</b><br>${safeAssistantMarkup(result.answer)}</p>`);
        $('chatlog').scrollTop=$('chatlog').scrollHeight;
        if(input.value.trim()===text)input.value='';
        chat.sources=result.products||[];chat.lastAnswer=result.answer;
        $('chatStatus').textContent='';
        renderChatActions(chat);
    }catch(error){
        if(activeChat===chat)$('chatStatus').textContent=error.message;
    }finally{
        if(activeChat===chat){chat.busy=false;$('sendQuestion').disabled=false;}
    }
}
function openStoreAssistant(){
    if(preview){$('notice').textContent='The AI assistant requires a connected backend.';return;}
    requireLogin(()=>openAssistant(role==='admin'?'admin':'customer'));
}
(async()=>{try { await deploymentReady; } catch(error) { $('notice').textContent=error.message;return; }
$('previewNotice').hidden=!preview;
if(preview){token=role='';}
initializeSearch();$('compareClear').addEventListener('click',()=>{comparison.clear();updateComparison();});chrome();if(token){try{let u=await api('profile');role=u.role;sessionStorage.role=role;chrome()}catch(e){sessionStorage.clear();token=role='';chrome()}}if(role==='admin')await adminPage();else await restoreCatalogueUrl()})();
window.addEventListener('popstate',()=>{if(role!=='admin')restoreCatalogueUrl();});
