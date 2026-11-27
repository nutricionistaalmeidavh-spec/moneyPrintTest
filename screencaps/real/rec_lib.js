// Gravador compartilhado: cursor visivel, ripple de clique e screencast do Chrome (sem ffmpeg).
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const W = 1600, H = 1000;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ease = t => 3 * t * t - 2 * t * t * t;

const CURSOR = `
(() => {
  const add = () => {
    if (document.getElementById('__cur')) return;
    const c = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    c.id = '__cur'; c.setAttribute('viewBox', '0 0 24 24');
    c.style.cssText = 'position:fixed;z-index:2147483647;width:26px;height:26px;pointer-events:none;left:-60px;top:-60px;filter:drop-shadow(0 2px 4px rgba(0,0,0,.4))';
    c.innerHTML = '<path d="M5 2l14 10-6 1 3 6-2.5 1.2-3-6L5 18z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/>';
    document.documentElement.appendChild(c);
    const mv = e => { c.style.left = (e.clientX - 2) + 'px'; c.style.top = (e.clientY - 1) + 'px'; };
    addEventListener('mousemove', mv, true); addEventListener('dragover', mv, true);
    addEventListener('mousedown', e => {
      const d = document.createElement('div');
      d.style.cssText = 'position:fixed;z-index:2147483646;width:48px;height:48px;border-radius:50%;background:rgba(232,96,44,.35);pointer-events:none;transform:translate(-50%,-50%) scale(.2);transition:transform .45s ease-out,opacity .45s ease-out;left:' + e.clientX + 'px;top:' + e.clientY + 'px';
      document.documentElement.appendChild(d);
      requestAnimationFrame(() => { d.style.transform = 'translate(-50%,-50%) scale(1.5)'; d.style.opacity = '0'; });
      setTimeout(() => d.remove(), 600);
    }, true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
})();`;

async function session({ name, state, explore, headed }) {
  const b = await chromium.launch({ channel: 'chrome', headless: !headed, args: headed ? ['--window-size=1620,1140'] : [] });
  const ctx = await b.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1, locale: 'pt-BR', ...(state ? { storageState: state } : {}) });
  await ctx.addInitScript(CURSOR);
  const p = await ctx.newPage();
  const FR = path.resolve('frames_' + name); fs.rmSync(FR, { recursive: true, force: true }); fs.mkdirSync(FR);
  const stamps = []; let fi = 0; const t0 = Date.now(); const marks = {};
  const cdp = await ctx.newCDPSession(p);
  const R = {
    b, ctx, p, explore, marks, cx: W / 2, cy: H + 40,
    mark(k) { marks[k] = (Date.now() - t0) / 1000; },
    async start() {
      if (explore) return;
      cdp.on('Page.screencastFrame', f => {
        const n = String(fi++).padStart(5, '0');
        fs.writeFileSync(path.join(FR, n + '.jpg'), Buffer.from(f.data, 'base64'));
        stamps.push([n, f.metadata.timestamp]);
        cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
      });
      fi = 0; stamps.length = 0; fs.rmSync(FR, { recursive: true, force: true }); fs.mkdirSync(FR);
      await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
    },
    async to(x, y, ms = 750) {
      const n = Math.max(12, Math.round(ms / 16)), x0 = R.cx, y0 = R.cy;
      for (let i = 1; i <= n; i++) { const k = ease(i / n); await p.mouse.move(x0 + (x - x0) * k, y0 + (y - y0) * k); await sleep(ms / n); }
      R.cx = x; R.cy = y;
    },
    async box(loc) { const l = typeof loc === 'string' ? p.locator(loc).first() : loc; await l.scrollIntoViewIfNeeded().catch(() => {}); return l.boundingBox(); },
    async click(loc, ms = 750, settle = 350) {
      const r = await R.box(loc); await R.to(r.x + r.width / 2, r.y + r.height / 2, ms); await sleep(150);
      await p.mouse.down(); await sleep(70); await p.mouse.up(); await sleep(settle);
    },
    async type(txt, delay = 85) { await p.keyboard.type(txt, { delay }); },
    async shot(n) { if (explore) await p.screenshot({ path: n + '.png' }); },
    async dump() {
      if (!explore) return;
      const els = await p.locator('button,a,input,select,canvas,[role=button],[role=tab]').evaluateAll(es => es.map(e => { const r = e.getBoundingClientRect(); return `${e.tagName}${e.name ? '[' + e.name + ']' : ''} "${(e.innerText || e.value || e.placeholder || e.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 40)}" @${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}`; }).filter(s => !/ 0x0| -\d+,/.test(s) && !s.includes('@0,0 0x0')));
      console.log('--- ' + p.url() + '\n' + els.slice(0, 120).join('\n'));
    },
    async stop(tag) {
      await sleep(400); await cdp.send('Page.stopScreencast').catch(() => {}); await sleep(300);
      cdp.removeAllListeners('Page.screencastFrame');
      const dir = FR + '_' + tag; fs.rmSync(dir, { recursive: true, force: true }); fs.renameSync(FR, dir); fs.mkdirSync(FR);
      fs.writeFileSync(dir + '.json', JSON.stringify({ stamps: stamps.slice(), t0: t0 / 1000, marks }));
      return dir + ' frames=' + stamps.length;
    },
    async finish() {
      await sleep(400);
      if (!explore) await cdp.send('Page.stopScreencast').catch(() => {});
      await sleep(300); await ctx.close(); await b.close();
      if (!explore) {
        fs.writeFileSync(FR + '.json', JSON.stringify({ stamps, t0: t0 / 1000, marks }));
        console.log('FRAMES', fi, JSON.stringify(marks));
      }
    },
  };
  return R;
}
module.exports = { session, sleep, W, H };
