(() => {
  // Identidade visual: mantém o fundo marrom e destaca textos de ações em amarelo negrito.
  const applyColors = () => {
    if (document.getElementById('xango-yellow-actions')) return;
    const style = document.createElement('style');
    style.id = 'xango-yellow-actions';
    style.textContent = `
      button:not(.close):not([aria-label*="Fechar"]),
      input[type="button"], input[type="submit"],
      a.btn, a.button, .btn, .button {
        color: #ffdf45 !important;
        font-weight: 800 !important;
      }
      button *, .btn *, .button * { color: inherit !important; font-weight: inherit !important; }
    `;
    (document.head || document.documentElement).appendChild(style);
  };
  applyColors();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', applyColors, {once:true});

  // Cores sem alterar os valores ou a lógica do financeiro.
  const financialColors = () => {
    if (!document.getElementById('xango-finance-colors')) {
      const style = document.createElement('style');
      style.id = 'xango-finance-colors';
      style.textContent = '.xango-fin-title{color:#ffdf45!important;font-weight:800!important}.xango-fin-paid{color:#5cff86!important;font-weight:800!important}.xango-fin-debt{color:#ff7777!important;font-weight:800!important}';
      document.head.appendChild(style);
    }
    const titles = new Set(['Sessão cigana','Gastos loja','Sessão de Exu','Sessão especial','Segurança do ano','Ancestrais','Sessão Cosme','Mensalidades']);
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const parent = node.parentElement;
      if (!parent || parent.closest('script,style,textarea,input,button,select,[contenteditable],.xango-fin-paid,.xango-fin-debt,.xango-fin-title')) continue;
      const text = node.nodeValue;
      if (!text || !text.trim()) continue;
      const container = parent.closest('div,article,section');
      if (!container) continue;
      const bg = getComputedStyle(container).backgroundColor;
      const brown = /rgba?\((\d+),\s*(\d+),\s*(\d+)/.exec(bg);
      if (!brown || !(Number(brown[1]) > Number(brown[2])*1.12 && Number(brown[2]) > Number(brown[3])*1.12 && Number(brown[1]) < 180)) continue;
      if (titles.has(text.trim())) {nodes.push([node,'title']);continue;}
      if (/Pago no mês:|Em aberto no mês:|Em aberto no Financeiro|Débitos na Inadimplência:/.test(text)) nodes.push([node,'labels']);
    }
    for (const [node,kind] of nodes) {
      if (!node.parentNode) continue;
      const fragment = document.createDocumentFragment();
      if (kind === 'title') {
        const span = document.createElement('span');span.className='xango-fin-title';span.textContent=node.nodeValue;fragment.appendChild(span);
      } else {
        const parts = node.nodeValue.split(/(Pago no mês:\s*R\$\s*[\d.,]+|Em aberto no mês:\s*R\$\s*[\d.,]+|Em aberto no Financeiro|Débitos na Inadimplência:\s*R\$\s*[\d.,]+)/gi);
        for (const part of parts) {
          if (!part) continue;
          const cls = /^Pago no mês:/i.test(part)?'xango-fin-paid':/^(Em aberto|Débitos)/i.test(part)?'xango-fin-debt':'';
          if (cls) {const span=document.createElement('span');span.className=cls;span.textContent=part;fragment.appendChild(span);}
          else fragment.appendChild(document.createTextNode(part));
        }
      }
      node.parentNode.replaceChild(fragment,node);
    }
  };
  const scheduleFinancialColors = () => { if (document.body) financialColors(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scheduleFinancialColors, {once:true});
  else scheduleFinancialColors();
  window.addEventListener('pageshow',scheduleFinancialColors);

  // Realce amarelo dos controles de abertura de link e barra de navegação.
  const highlightNavigation = () => {
    if (!document.getElementById('xango-navigation-yellow')) {
      const style = document.createElement('style');
      style.id = 'xango-navigation-yellow';
      style.textContent = `
        html { scrollbar-color: #ffdf45 #70452d; }
        ::-webkit-scrollbar { width: 9px; height: 9px; }
        ::-webkit-scrollbar-thumb { background: #ffdf45; border-radius: 10px; }
        ::-webkit-scrollbar-track { background: #70452d; }
        nav button, nav a, [role="tab"], [role="tablist"] button { color: #ffdf45 !important; font-weight: 800 !important; }
      `;
      document.head.appendChild(style);
    }
    document.querySelectorAll('button,a').forEach(el => {
      if (el.dataset.xangoLinkYellow) return;
      if (/abrir link de instala[cç][aã]o/i.test(el.textContent || '')) {
        el.style.setProperty('color','#ffdf45','important');
        el.style.setProperty('font-weight','800','important');
        el.dataset.xangoLinkYellow = '1';
      }
    });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded',highlightNavigation,{once:true});
  else highlightNavigation();
  window.addEventListener('pageshow',highlightNavigation);
  // Atualiza o aplicativo instalado ao abrir ou retornar a ele.
  // Não altera dados, credenciais ou mecanismos de sincronização.
  if (!('serviceWorker' in navigator) || location.protocol !== 'https:') return;
  let registration, pending=false, checking=false, refreshing=false, baseline=null;
  const busy=()=>window.GESTAO_UNSAVED_FORM||document.querySelector('#save-entry[data-saving="true"]')||document.activeElement?.matches('input,textarea,select,[contenteditable="true"]');
  const check=async()=>{
    if(document.hidden||checking||!navigator.onLine)return;
    checking=true;
    try{
      const url=new URL('./index.html',location.href);
      const response=await fetch(url,{cache:'no-store'});
      if(response.ok){
        const bytes=await response.arrayBuffer();
        const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
        if(baseline===null)baseline=digest;
        else if(baseline!==digest)pending=true;
      }
      await registration?.update();
    }catch{}finally{checking=false;}
    if(pending&&!busy()&&!refreshing){
      refreshing=true;
      try{if(window.GESTAO_STORAGE_FLUSH)await window.GESTAO_STORAGE_FLUSH();if(busy()){refreshing=false;return;}location.reload();}catch{refreshing=false;}
    }
  };
  const activate=()=>{if(registration?.waiting&&!busy())registration.waiting.postMessage('ACTIVATE_UPDATE');};
  navigator.serviceWorker.addEventListener('controllerchange',()=>{pending=true;void check();});
  navigator.serviceWorker.register('./sw.js').then(reg=>{
    registration=reg;activate();
    reg.addEventListener('updatefound',()=>{const worker=reg.installing;worker?.addEventListener('statechange',()=>{if(worker.state==='installed')activate();});});
    void check();
  }).catch(()=>{});
  const tick=()=>{activate();void check();};
  setInterval(tick,60000);
  document.addEventListener('visibilitychange',tick);
  window.addEventListener('pageshow',tick);
  window.addEventListener('focus',tick);
  window.addEventListener('online',tick);
})();
