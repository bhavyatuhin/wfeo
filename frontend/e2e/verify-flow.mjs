import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright';

const baseUrl = process.env.WFEO_BASE_URL ?? 'http://127.0.0.1:5173';
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ acceptDownloads: true, viewport: { width: 1600, height: 1100 } });
const pageErrors = [];

page.on('pageerror', (error) => pageErrors.push(error.message));
// Raster tiles are decorative for this workflow; skip them so the test exercises
// the actual application/data flow without depending on a tile provider.
await page.route(/https:\/\/[^/]*tile\.openstreetmap\.org\//, (route) => route.abort());

async function openOperations(studyId) {
  await page.getByRole('button', { name: 'Map', exact: true }).click();
  const studySelect = page.getByLabel('Study region');
  await studySelect.waitFor({ state: 'visible' });
  await studySelect.selectOption(studyId);
  await page.getByRole('button', { name: 'Operations', exact: true }).click();

  const workspace = page.getByRole('region', { name: 'Road network disruption analysis' });
  await workspace.waitFor({ state: 'visible' });
  await page.waitForFunction(() => {
    const status = document.querySelector('.network-status')?.textContent ?? '';
    return /ROAD LINKS$/.test(status) || status === 'DATA ERROR';
  }, undefined, { timeout: 180_000 });
  const status = await workspace.locator('.network-status').textContent();
  assert.match(status ?? '', /ROAD LINKS$/, `${studyId}: network data did not load: ${status}`);
  await workspace.locator('.network-population').waitFor({ state: 'visible' });
  await workspace.getByText(/Live recalculation from [1-9][0-9,]* boundary-weighted population cells/i).waitFor({ state: 'visible', timeout: 60_000 });
  await workspace.locator('.network-matrix tbody tr').first().waitFor({ state: 'visible' });

  const candidates = workspace.locator('.network-candidate-list input[type="checkbox"]');
  await candidates.first().waitFor({ state: 'visible' });
  assert.ok(await candidates.count() >= 2, `${studyId}: fewer than two closure candidates loaded`);
  return workspace;
}

try {
  await page.goto(baseUrl, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  await page.getByText('R-ACCESS · Transport resilience', { exact: true }).waitFor({ state: 'visible' });
  await page.getByRole('status').filter({ hasText: 'Workspace ready' }).first().waitFor({ state: 'visible' });

  for (const studyId of ['savar', 'bhayli']) {
    const workspace = await openOperations(studyId);

    const closureCount = workspace.locator(':scope > .network-kpis > div:nth-child(4) strong');
    await workspace.getByRole('button', { name: 'Clear simulated closures' }).click();
    await page.waitForFunction(() => {
      const node = document.querySelector('.network-analysis > .network-kpis > div:nth-child(4) strong');
      return node?.textContent?.trim() === '0';
    });
    const candidates = workspace.locator('.network-candidate-list input[type="checkbox"]');
    await candidates.nth(0).check();
    await candidates.nth(1).check();
    await page.waitForFunction(() => {
      const node = document.querySelector('.network-analysis > .network-kpis > div:nth-child(4) strong');
      return node?.textContent?.trim() === '2';
    });
    assert.equal((await closureCount.textContent())?.trim(), '2');

    const matrixRows = await workspace.locator('.network-matrix tbody tr').count();
    assert.ok(matrixRows > 0, `${studyId}: facility accessibility matrix is empty`);

    const jsonDownloadPromise = page.waitForEvent('download');
    await workspace.getByRole('button', { name: 'Export scenario JSON' }).click();
    const jsonDownload = await jsonDownloadPromise;
    assert.equal(jsonDownload.suggestedFilename(), `r-access-${studyId}-scenario.json`);
    const jsonPath = await jsonDownload.path();
    assert.ok(jsonPath);
    const report = JSON.parse(await readFile(jsonPath, 'utf8'));
    assert.equal(report.schemaVersion, 1);
    assert.equal(report.studyArea.id, studyId);
    assert.equal(report.scenario.selectedClosureCount, 2);
    assert.ok(report.facilityImpacts.length > 0);
    assert.ok(report.populationReference?.activeScenario?.cellCount > 0);

    const csvDownloadPromise = page.waitForEvent('download');
    await workspace.getByRole('button', { name: 'Export facility CSV' }).click();
    const csvDownload = await csvDownloadPromise;
    assert.equal(csvDownload.suggestedFilename(), `r-access-${studyId}-facility-impacts.csv`);
    const csvPath = await csvDownload.path();
    assert.ok(csvPath);
    const csv = await readFile(csvPath, 'utf8');
    assert.match(csv, /^"facility_id","facility_name","category"/);
    assert.ok(csv.trim().split(/\r?\n/).length > 1, `${studyId}: CSV has no facility rows`);

    console.log(`PASS ${studyId}: committed roads/facilities/exposure/population loaded; closures recomputed; ${matrixRows} facilities; JSON and CSV exports verified.`);
  }

  assert.deepEqual(pageErrors, [], 'browser runtime errors occurred');
} finally {
  await browser.close();
}
