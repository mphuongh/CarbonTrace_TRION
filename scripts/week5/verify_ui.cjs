const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.WEEK5_PLAYWRIGHT || 'playwright');

async function main() {
  const [url, output, mode, issued, retired, remaining] = process.argv.slice(2);
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/);
  const browser = await chromium.launch({
    executablePath: process.env.WEEK5_BROWSER,
    headless: true,
  });
  try {
    const page = await browser.newPage({ viewport: {width: 1000, height: 720} });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on('pageerror', error => errors.push(String(error)));
    await page.goto(url);
    const read = async () => {
      await page.waitForFunction(() => document.querySelector('#status').textContent === 'Balances loaded');
      const result = {};
      for (const field of ['issued', 'retired', 'remaining', 'holder_status', 'source_status']) {
        result[field] = await page.locator('#' + field).textContent();
      }
      assert.deepEqual(result, { issued, retired, remaining, holder_status: 'Matched', source_status: 'Matched' });
      return result;
    };
    const before = await read();
    await page.screenshot({path: path.join(output, 'display-before.png')});
    let after = null;
    if (mode === 'deny') {
      const attempt = await page.request.post(url + '/fixture-denial');
      assert.equal(attempt.status(), 200, await attempt.text());
      const response = page.waitForResponse(item => item.url() === url + '/state');
      await page.getByRole('button', {name: 'Refresh balances'}).click();
      assert.equal((await response).status(), 200);
      after = await read();
      assert.deepEqual(after, before);
      await page.screenshot({path: path.join(output, 'display-after.png')});
    }
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({browser: browser.version(), before, after, page_errors: errors}));
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
