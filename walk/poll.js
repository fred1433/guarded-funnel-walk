() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.opacity !== '0'; };
  const h = [...document.querySelectorAll('h1,h2,h3,legend,label')].filter(vis).map(e => e.innerText.trim()).filter(Boolean).slice(0, 3).join(' | ');
  const pt = document.elementFromPoint(195, 420);
  const busy = [...document.querySelectorAll('[aria-busy="true"], [class*="loading" i], [class*="spinner" i], [class*="overlay" i], [role=progressbar]')].filter(vis).map(e => (e.className && e.className.toString ? e.className.toString() : e.tagName).slice(0, 60) + ':' + (e.getAttribute('aria-valuenow') || ''));
  const btns = [...document.querySelectorAll('button')].filter(e => vis(e) && !e.disabled).length;
  return {url: location.pathname + location.search, h, pt: pt ? (pt.tagName + '.' + (pt.className && pt.className.toString ? pt.className.toString().slice(0, 40) : '')) : null, busy, btns, txt: document.body.innerText.slice(0, 120).replace(/\s+/g, ' ')};
}
