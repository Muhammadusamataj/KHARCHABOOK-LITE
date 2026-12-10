'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const {chromium} = require(process.env.QP_PLAYWRIGHT);
const root = process.env.QP_URL;
assert(process.env.QP_DISPOSABLE === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(root || ''));

async function api(route, payload, method) {
  const response = await fetch(root + '/api/' + route, {
    method: method || (payload ? 'POST' : 'GET'),
    headers: {'X-KB': '1', 'Content-Type': 'application/json'},
    body: payload ? JSON.stringify(payload) : undefined,
  });
  assert(response.ok, route + ': HTTP ' + response.status);
  return response.json();
}

function inView(locator) {
  return locator.evaluate(element => {
    const bounds = element.getBoundingClientRect();
    const hit = document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
    return bounds.height > 0 && bounds.top >= 0 && bounds.bottom <= innerHeight &&
      (hit === element || element.contains(hit));
  });
}

async function main() {
  const info = await api('info');
  assert.equal(info.db, process.env.QP_EXPECT_DB);
  const {id} = await api('ledgers', {name:'Synthetic scroll check', type:'plot', opening:1000});
  await api('expenses', {ledger_id:id, description:'Synthetic fixture', date:'2026-11-16', voucher:'V8', amount:700});
  // Enough milestones to overflow the dialog: every one must stay reachable by scrolling.
  for (let n = 1; n <= 14; n++) {
    await api('construction-schedule?ledger=' + id, {kind:'milestone', title:'Synthetic milestone ' + n, status:'Planned', order:n}, 'PUT');
  }
  const before = await api('ledger/' + id);
  const failures = [];
  const browser = await chromium.launch({channel:'msedge'});
  const cases = [
    ['Supporting Documents', '[data-action="supporting-documents"]', '#pfFormTitle', '#pfSave'],
    ['Project File', '[data-m="project-file"]', '#pfFormTitle', '#pfSave'],
    ['Construction Schedule', '[data-action="construction-schedule"]', '#scNew', '#scCancelMilestone'],
    ['Construction Schedule', '[data-action="construction-schedule"]', null, '#scList .settings-row:last-child [data-schedule-edit]'],
    ['Contractor Agreements', '[data-m="contractors"]', null, '#contractorForm button[type="submit"]'],
  ];

  try {
    for (const [width, height, theme] of [[1280, 720, 'light'], [1024, 600, 'dark']]) {
      const page = await browser.newPage({viewport:{width,height}, colorScheme:theme, reducedMotion:'reduce'});
      page.setDefaultTimeout(30000);
      for (const [name, trigger, openEditor, lastControl] of cases) {
        try {
          await page.goto(root + '/?view=ledger&id=' + id);
          if (trigger.startsWith('[data-m=')) await page.locator('[data-action="ledger-menu"]').click();
          else await page.locator('[data-action="register-work-menu"]').click();
          await page.locator(trigger).click();
          const dialog = page.getByRole('dialog', {name, exact:true});
          const body = dialog.locator('.sheet-body');
          await dialog.waitFor();
          await page.waitForTimeout(250);
          if (openEditor) await dialog.locator(openEditor).click();
          const bodyRect = await body.boundingBox();
          const outer = await dialog.boundingBox();
          // Enter a visible part of the body and send real wheel input. Avoid
          // clicking the lower controls until scrolling made them reachable.
          await page.mouse.move(outer.x + outer.width * .6, Math.min(bodyRect.y + 45, height - 70));
          await page.mouse.wheel(0, 2200);
          let reached = false;
          for (let attempt = 0; attempt < 16; attempt++) {
            reached = await inView(dialog.locator(lastControl));
            if (reached) break;
            await page.waitForTimeout(75);
          }
          const scroll = await dialog.evaluate(el => ({
            shell: el.scrollTop,
            body: el.querySelector('.sheet-body').scrollTop,
            shellOverflow: getComputedStyle(el).overflowY,
            bodyOverflow: getComputedStyle(el.querySelector('.sheet-body')).overflowY,
          }));
          if (process.env.QP_IMAGES) {
            const filename = name.toLowerCase().replaceAll(' ', '-') + '-' + width + '.png';
            await page.screenshot({path:path.join(process.env.QP_IMAGES, filename)});
          }
          assert(scroll.shell > 0 || scroll.body > 0, 'wheel left both scroll offsets at zero ' + JSON.stringify(scroll));
          assert(reached, 'lower control cannot be reached with wheel');
          assert(await inView(dialog.locator('.sheet-head [data-close]')), 'header Close must remain reachable');
          assert(await inView(dialog.locator('.sheet-foot [data-close]')), 'footer Close must remain reachable');
          assert.equal(await dialog.evaluate(el => el.scrollWidth - el.clientWidth), 0, 'unexpected dialog horizontal overflow');
          await dialog.locator('.sheet-head [data-close]').focus();
          await page.keyboard.press('Tab');
          assert(await body.evaluate(el => el === document.activeElement), 'scroll area must be keyboard reachable');
          await page.keyboard.press('Home');
          await page.waitForFunction(selector => document.querySelector(selector).scrollTop === 0,
            '.scrim [aria-modal="true"] .sheet-body');
          await page.keyboard.press('PageDown');
          await page.waitForFunction(selector => document.querySelector(selector).scrollTop > 0,
            '.scrim [aria-modal="true"] .sheet-body');
          await dialog.locator('.sheet-foot [data-close]').click();
          await dialog.waitFor({state:'hidden'});
          console.log('PASS', info.version, width, height, theme, name, 'wheel, keyboard and bottom/Close actions', JSON.stringify(scroll));
        } catch (error) {
          console.log('FAIL', info.version, width, height, name, error.message);
          failures.push(name + ' ' + width);
        }
      }
      await page.close();
    }
    const after = await api('ledger/' + id);
    assert.deepEqual(after.items,before.items);
    assert.equal(after.total,before.total);
    console.log('PASS disposable ledger rows, voucher and total unchanged');
    assert.deepEqual(failures, []);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
