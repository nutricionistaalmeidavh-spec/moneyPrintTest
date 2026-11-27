// Grava a demo real do DocuSeal (demo.docuseal.tech) com cursor visivel.
// node record_docuseal.js [explore]
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const EXPLORE = process.argv[2] === 'explore';
const W = 1600, H = 1000;
const sleep = ms => new Promise(r => setTimeout(r, ms));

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
    addEventListener('mousemove', mv, true); addEventListener('dragover', mv, true); addEventListener('drag', mv, true);
    addEventListener('mousedown', e => {
      const d = document.createElement('div');
      d.style.cssText = 'position:fixed;z-index:2147483646;width:48px;height:48px;border-radius:50%;background:rgba(232,96,44,.35);pointer-events:none;transform:translate(-50%,-50%) scale(.2);transition:transform .45s ease-out,opacity .45s ease-out;left:' + e.clientX + 'px;top:' + e.clientY + 'px';
      document.documentElement.appendChild(d);
      requestAnimationFrame(() => { d.style.transform = 'translate(-50%,-50%) scale(1.5)'; d.style.opacity = '0'; });
      setTimeout(() => d.remove(), 600);
    }, true);
    if (window.__last) mv(window.__last);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
})();`;

function ease(t) { return 3 * t * t - 2 * t * t * t; }

(async () => {
  const b = await chromium.launch({ channel: 'chrome' });
  const ctx = await b.newContext({
    viewport: { width: W, height: H }, deviceScaleFactor: 1, locale: 'pt-BR',
  });
  await ctx.addInitScript(CURSOR);
  const p = await ctx.newPage();
  const FR = path.resolve('frames'); fs.rmSync(FR, { recursive: true, force: true }); fs.mkdirSync(FR);
  const stamps = []; let fi = 0;
  const cdp = await ctx.newCDPSession(p);
  if (!EXPLORE) {
    cdp.on('Page.screencastFrame', async f => {
      const n = String(fi++).padStart(5, '0');
      fs.writeFileSync(path.join(FR, n + '.jpg'), Buffer.from(f.data, 'base64'));
      stamps.push([n, f.metadata.timestamp]);
      cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
    });
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
  }
  let cx = W / 2, cy = H + 40;
  const to = async (x, y, ms = 750) => {
    const n = Math.max(12, Math.round(ms / 16)), x0 = cx, y0 = cy;
    for (let i = 1; i <= n; i++) { const k = ease(i / n); await p.mouse.move(x0 + (x - x0) * k, y0 + (y - y0) * k); await sleep(ms / n); }
    cx = x; cy = y;
  };
  const center = async sel => { const r = await p.locator(sel).first().boundingBox(); return [r.x + r.width / 2, r.y + r.height / 2]; };
  const shot = async name => { if (EXPLORE) await p.screenshot({ path: name + '.png' }); };
  const marks = {}; const t0 = Date.now(); const mark = k => { marks[k] = (Date.now() - t0) / 1000; };

  await p.goto('https://demo.docuseal.tech', { waitUntil: 'networkidle', timeout: 60000 });
  mark('home'); await sleep(900);

  // 1. subir o contrato
  const [ux, uy] = await center('text=Upload a New Document');
  await to(ux, uy, 900); await sleep(250);
  await p.mouse.down(); await sleep(80); await p.mouse.up();
  await p.setInputFiles('#file_dropzone_input', path.resolve('contrato.pdf'));
  await p.waitForURL(/templates\/\d+\/edit/, { timeout: 60000 });
  await p.waitForLoadState('networkidle'); await sleep(900);
  mark('builder'); await shot('r1_builder');

  // 2. arrastar Assinatura para a linha do contratante
  const sig = p.locator('button[draggable=true]', { hasText: 'Signature' }).first();
  const sb = await sig.boundingBox();
  await to(sb.x + sb.width / 2, sb.y + sb.height / 2, 900); await sleep(300);
  mark('drag_sig');
  await p.mouse.down(); await sleep(120);
  await to(1000, 700, 500); await to(340, 882, 850); await sleep(200);
  await p.mouse.up(); await sleep(1100);
  mark('drop_sig'); await shot('r2_sig');

  // 3. arrastar Data para a linha de local e data
  const dt = p.locator('button[draggable=true]', { hasText: 'Date' }).first();
  const db = await dt.boundingBox();
  await to(db.x + db.width / 2, db.y + db.height / 2, 800); await sleep(250);
  await p.mouse.down(); await sleep(120);
  await to(900, 760, 450); await to(600, 797, 650); await sleep(200);
  await p.mouse.up(); await sleep(1100);
  mark('drop_date'); await shot('r3_date');

  if (EXPLORE) {
    const els = await p.locator('button,a,input,canvas').evaluateAll(es => es.map(e => { const r = e.getBoundingClientRect(); return `${e.tagName} "${(e.innerText || e.value || '').trim().replace(/\s+/g, ' ').slice(0, 40)}" @${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}`; }).filter(s => !s.includes('0x0')));
    console.log(els.join('\n'));
  }

  // 4. abrir o formulario de assinatura na mesma aba
  const [syx, syy] = await center('text=SIGN YOURSELF');
  await to(syx, syy, 800); await sleep(200);
  const popP = ctx.waitForEvent('page', { timeout: 20000 });
  await p.mouse.down(); await sleep(80); await p.mouse.up();
  const pop = await popP; await pop.waitForLoadState('domcontentloaded');
  const signUrl = pop.url(); await pop.close();
  await p.goto(signUrl, { waitUntil: 'networkidle' }); await sleep(1200);
  mark('sign_form'); await shot('r4_signform');

  const dump = async () => { if (!EXPLORE) return; const els = await p.locator('button,a,input,canvas,label').evaluateAll(es => es.map(e => { const r = e.getBoundingClientRect(); return `${e.tagName} "${(e.innerText || e.value || e.placeholder || '').trim().replace(/\s+/g, ' ').slice(0, 40)}" @${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}`; }).filter(s => !s.includes('0x0'))); console.log('---\n' + els.join('\n')); };
  const clickText = async (txt, ms = 700) => { const btn = p.locator('button', { hasText: txt }).first(); const r = (await btn.count()) ? await btn.boundingBox() : null; const [x, y] = r ? [r.x + r.width / 2, r.y + r.height / 2] : await center(`text=${txt}`); await to(x, y, ms); await sleep(180); await p.mouse.down(); await sleep(80); await p.mouse.up(); };

  // 5. data de hoje e proximo
  await clickText('Definir Hoje'); await sleep(700);
  await clickText('PRÓXIMO'); await sleep(1300);
  mark('sig_step'); await shot('r5_sigstep'); await dump();
  if (EXPLORE && process.argv[3] !== 'deep') { await b.close(); return; }


  // 6. assinatura digitada (fonte cursiva do proprio DocuSeal)
  await clickText('INSERIR', 700); await sleep(600);
  if (EXPLORE) { const ins = await p.locator('input:visible,textarea:visible').evaluateAll(es => es.map(e => e.outerHTML.slice(0, 200) + ' @' + JSON.stringify(e.getBoundingClientRect()))); console.log('INPUTS\n' + ins.join('\n')); }
  const ti = p.locator('#signature_text_input'); if (await ti.count()) { const r = await ti.boundingBox(); await to(r.x + r.width / 2, r.y + r.height / 2, 500); await p.mouse.down(); await p.mouse.up(); }
  await p.keyboard.press('Control+A'); await p.keyboard.press('Backspace'); await sleep(250);
  await p.keyboard.type('Victor Hugo', { delay: 95 });
  await sleep(900);
  mark('signed_drawn'); await shot('r6_drawn'); await dump();
  // 7. concluir
  await clickText('ASSINAR E COMPLETAR', 750);
  await sleep(3500);
  mark('done'); await shot('r7_done'); await dump();
  await to(800, 420, 900); await sleep(1500);

  if (EXPLORE) { await b.close(); return; }
  await cdp.send('Page.stopScreencast').catch(() => {}); await sleep(300);
  await ctx.close(); await b.close();
  const out = path.resolve('frames.json');
  fs.writeFileSync(out, JSON.stringify({ stamps, t0: t0 / 1000 }));
  fs.writeFileSync('docuseal_real.marks.json', JSON.stringify(marks, null, 2));
  console.log(out); console.log(JSON.stringify(marks));
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
