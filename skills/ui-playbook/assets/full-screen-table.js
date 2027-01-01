// A "Full screen" button for every data table inside .wrap, .scroll or .tbox. Put the script at the end of the page.
// The table keeps its place in the page (popover lifts it to the top layer), so sorting, clicks and scrolling still work.
(function () {
  'use strict';
  var H = document.documentElement, shown = null, locked = [], oldOverflow = '';
  if (!HTMLElement.prototype.showPopover) return;
  var css = document.createElement('style');
  css.textContent = '.pt{min-width:0;max-width:100%}#sheet,#sheet>*{min-width:0}@media (max-width:480px){.browse{grid-template-columns:minmax(0,1fr)!important}}.pt+.pt{margin-top:14px}.pt-head{display:flex;justify-content:flex-end;align-items:center;gap:16px;margin:0 0 6px}.pt-name{display:none}' +
    '.pt-btn,.hd .pt-btn{all:unset;box-sizing:border-box;flex:none;display:inline-flex;align-items:center;gap:8px;min-height:36px;padding:0 12px;border:1px solid var(--rule,var(--t-rule,#D9D9D9));border-radius:2px;background:var(--bg,var(--t-bg,#fff));color:var(--link,var(--t-link,#1E293B));font:13px Arial,Helvetica,sans-serif;text-decoration:none;cursor:pointer}' +
    '.pt-btn:hover{background:var(--panel,var(--t-panel,#F5F5F4));border-color:var(--muted,var(--t-muted,#595959))}.pt-btn:focus-visible,.hd .pt-btn:focus-visible{outline:3px solid var(--focus,#0F766E);outline-offset:2px}' +
    '.pt.full{position:fixed;inset:0;box-sizing:border-box;width:100vw;height:100vh;height:100dvh;max-width:none;max-height:none;margin:0;border:0;padding:14px 24px 20px;overflow:hidden;display:flex;flex-direction:column;background:var(--bg,var(--t-bg,#fff));color:var(--text,var(--t-text,#000))}' +
    '.pt.full>.pt-head{justify-content:space-between;margin:0 0 12px}.pt.full .pt-name{display:block;min-width:0;font-size:18px;font-weight:bold;line-height:1.3;color:var(--text,var(--t-text,#000))}' +
    '.pt.full>.pt-body{flex:0 1 auto;min-height:0;max-height:none;margin:0;overflow:auto;overscroll-behavior:contain}' +
    '.pt.full thead th{position:sticky;top:0;z-index:3}.pt.full thead th:first-child{z-index:4}.pt.full table.pt-narrow{width:auto;min-width:min(100%,900px)}' +
    '.hd .pt.full thead th{background:var(--bg,var(--t-bg,#fff));box-shadow:0 1px 0 var(--rule,var(--t-rule,#D9D9D9))}.hd .pt.full td:last-child,.hd .pt.full th:last-child{padding-right:14px}' +
    '@media (max-width:900px){.pt-btn,.hd .pt-btn{min-height:44px}.pt.full{padding:10px 12px 12px}.pt.full .pt-name{font-size:16px}}@media print{.pt-head{display:none}}';
  document.head.appendChild(css);

  function icon(close) { return "<svg width='14' height='14' viewBox='0 0 14 14' aria-hidden='true'><path d='" + (close ? 'M5 1v4H1M9 1v4h4M5 13V9H1M9 13V9h4' : 'M1 5V1h4M13 5V1H9M1 9v4h4M13 9v4H9') + "' fill='none' stroke='currentColor' stroke-width='1.5'/></svg>"; }
  function tidy(s) { return s.replace(/\s+/g, ' ').trim(); }
  function textOf(h) {
    return tidy(h.textContent);
  }
  function tableName(p) {
    var k = p.querySelector('.pt-body'), d = p.closest('details'), x, h, i;
    if (k.hasAttribute('data-name')) return k.getAttribute('data-name');
    if (d) { x = textOf(d.querySelector('summary')); if (!/^Show the figures$/.test(x)) return x; }
    for (x = p; x && x !== document.body; x = x.parentElement) for (h = x.previousElementSibling; h; h = h.previousElementSibling) {
      var heads = h.matches('h1,h2,h3,h4') ? [h] : h.querySelectorAll('h1,h2,h3,h4');
      for (i = heads.length - 1; i >= 0; i--) if (textOf(heads[i])) return textOf(heads[i]);
    }
    return document.title;
  }
  function label(p) {
    var b = p.querySelector('.pt-btn'), isOpen = p === shown, name = tableName(p);
    b.innerHTML = icon(isOpen) + '<span>' + (isOpen ? 'Exit full screen' : 'Full screen') + '</span>';
    b.setAttribute('aria-label', b.textContent + ': ' + name);
    p.querySelector('.pt-name').textContent = name;
  }
  function release() {
    locked.forEach(function (x) { x.inert = false; }); locked = [];
    H.style.overflow = oldOverflow; shown = null;
  }
  function close(toButton) {
    var p = shown; if (!p) return;
    release();
    if (!p.isConnected) return;
    p.hidePopover(); p.removeAttribute('popover'); p.classList.remove('full'); ['role', 'aria-modal', 'aria-label'].forEach(function (a) { p.removeAttribute(a); });
    label(p);
    if (toButton) p.querySelector('.pt-btn').focus();
  }
  function open(p) {
    var name = tableName(p), x, c;
    shown = p; label(p);
    p.setAttribute('popover', 'manual'); p.setAttribute('role', 'dialog'); p.setAttribute('aria-modal', 'true'); p.setAttribute('aria-label', name);
    p.classList.add('full'); p.showPopover();
    for (x = p; x !== document.body; x = x.parentElement) for (c = x.parentElement.firstElementChild; c; c = c.nextElementSibling)
      if (c !== x && !c.inert && !/^(SCRIPT|STYLE)$/.test(c.tagName)) { c.inert = true; locked.push(c); }
    oldOverflow = H.style.overflow; H.style.overflow = 'hidden';
    p.querySelector('.pt-btn').focus();
  }
  function attach() {
    if (shown && !shown.isConnected) release();  // the page was drawn again and the open table is gone: free the page
    [].forEach.call(document.querySelectorAll('.wrap,.scroll,.tbox'), function (k) {
      if (k.classList.contains('pt-body') || !k.querySelector('table')) return;
      var p = document.createElement('div'), d = document.createElement('div'), b = document.createElement('button'), s = document.createElement('div');
      p.className = 'pt';
      d.className = 'pt-head'; s.className = 'pt-name'; b.className = 'pt-btn'; b.type = 'button';
      b.addEventListener('click', function (e) { e.stopPropagation(); if (shown) close(true); else open(p); });
      d.appendChild(s); d.appendChild(b);
      k.parentNode.insertBefore(p, k); p.appendChild(d); p.appendChild(k); k.classList.add('pt-body');
      if (!k.hasAttribute('tabindex')) k.tabIndex = 0;
      var t = k.querySelector('table'), r = t.querySelector('tr');
      if (r && r.children.length < 5 && !t.classList.contains('g')) t.classList.add('pt-narrow');
      label(p);
    });
  }
  document.addEventListener('keydown', function (e) { if (shown && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(true); } }, true);
  window.addEventListener('hashchange', function () { close(false); });
  new MutationObserver(attach).observe(document.body, { childList: true, subtree: true });
  attach();
})();
