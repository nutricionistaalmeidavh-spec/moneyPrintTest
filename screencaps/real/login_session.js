// Abre uma janela visivel para o Victor fazer login; salva a sessao quando ele entrar.
// node login_session.js <url> <arquivo-sessao.json>
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [url, out] = process.argv.slice(2);
  const b = await chromium.launch({ channel: 'chrome', headless: false, args: ['--window-size=1280,900'] });
  const ctx = await b.newContext({ viewport: null, locale: 'pt-BR' });
  const p = await ctx.newPage();
  await p.goto(url, { waitUntil: 'networkidle', timeout: 60000 }); await p.waitForTimeout(3000);
  const mode = process.argv[4] || '';
  try {
    if (mode === 'ospos') {
      await p.fill('input[name=username]', 'admin');
      await p.focus('input[type=password]');
    } else if (mode === 'traccar') {
      const reg = p.getByRole('button', { name: /register|registrar|cadastr/i }).first();
      if (await reg.count()) { await reg.click(); await p.waitForTimeout(1500); }
      const name = p.locator('input[name=name]'); if (await name.count()) await name.fill('ArtiSys Demo');
      const mail = p.locator('input[name=email], input[type=email]').first(); if (await mail.count()) await mail.fill('artisysdev.demo' + Date.now().toString().slice(-5) + '@example.com');
      await p.locator('input[type=password]').first().focus();
    }
  } catch (e) { console.log('prefill falhou:', e.message); }
  console.log('JANELA ABERTA', url, p.url());
  const t0 = Date.now();
  while (Date.now() - t0 < 15 * 60 * 1000) {
    await p.waitForTimeout(2000);
    if (p.isClosed()) break;
    const pw = await p.locator('input[type=password]:visible').count().catch(() => 1);
    if (pw === 0 && !/login/i.test(p.url())) {
      await p.waitForTimeout(4000);
      const pw2 = await p.locator('input[type=password]:visible').count().catch(() => 1);
      if (pw2 > 0 || /login|register/i.test(p.url())) continue;
      await ctx.storageState({ path: out });
      console.log('SESSAO SALVA', out, p.url());
      break;
    }
  }
  await b.close().catch(() => {});
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
