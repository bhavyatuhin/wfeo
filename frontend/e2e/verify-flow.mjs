import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright';

const baseUrl = process.env.WFEO_BASE_URL ?? 'http://127.0.0.1:5173';
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ acceptDownloads: true, viewport: { width: 1600, height: 1100 } });
const pageErrors = [];

page.on('pageerror', (error) => pageErrors.push(error.stack ?? error.message));
// Raster tiles are decorative for this workflow; skip them so the test exercises
// the actual application/data flow without depending on a tile provider.
await page.route(/https:\/\/[^/]*tile\.openstreetmap\.org\//, (route) => route.abort());

async function verifyMapLayers(studyId) {
  const layerRow = (name) => page.locator('.layers label').filter({ hasText: name }).first();
  const waitForLoaded = async (name) => {
    const row = layerRow(name);
    await row.getByText(/Loaded · [1-9][0-9,]* features/).waitFor({ state: 'visible', timeout: 180_000 });
    return row.getByText(/Loaded · [1-9][0-9,]* features/).textContent();
  };

  await waitForLoaded('Study-area boundary');
  await waitForLoaded('Road network used in scenario analysis');
  for (const name of ['Road nodes / intersections', 'Essential facilities', 'Roads intersecting stable flow corridors', 'Roads intersecting sensitive flow corridors']) {
    const row = layerRow(name);
    const checkbox = row.locator('input[type="checkbox"]');
    if (!(await checkbox.isChecked())) {
      // The native checkbox is visually hidden; interact with its visible label,
      // exactly as a user does in the layer panel.
      await row.locator('.check').click();
      await page.waitForFunction((layerName) => {
        const match = Array.from(document.querySelectorAll('.layers label'))
          .find((item) => item.textContent?.includes(layerName));
        return match?.querySelector('input[type="checkbox"]')?.checked === true;
      }, name);
    }
    await waitForLoaded(name);
  }
  console.log(`PASS ${studyId}: study boundary, roads, intersections, facilities, stable-flow and sensitivity-flow layers loaded from committed GeoJSON.`);
}

async function openOperations(studyId) {
  await page.getByRole('button', { name: 'Map', exact: true }).click();
  const studySelect = page.getByLabel('Study region');
  await studySelect.waitFor({ state: 'visible' });
  await studySelect.selectOption(studyId);
  await verifyMapLayers(studyId);
  await page.getByRole('button', { name: 'Operations', exact: true }).click();

  const workspace = page.getByRole('region', { name: 'Road network disruption analysis' });
  await workspace.waitFor({ state: 'visible' });
  await page.waitForFunction(() => {
    const status = document.querySelector('.network-status')?.textContent ?? '';
    return /^[0-9,]+ ROUTABLE LINKS(?: · [0-9,]+ DIRECTION-UNKNOWN EXCLUDED)?$/.test(status) || status === 'DATA ERROR';
  }, undefined, { timeout: 180_000 });
  const status = await workspace.locator('.network-status').textContent();
  assert.match(status ?? '', /^[0-9,]+ ROUTABLE LINKS(?: · [0-9,]+ DIRECTION-UNKNOWN EXCLUDED)?$/, `${studyId}: network data did not load: ${status}`);
  await workspace.locator('.network-population').waitFor({ state: 'visible' });
  await workspace.getByText(/Live recalculation from [1-9][0-9,]* boundary-weighted population cells/i).waitFor({ state: 'visible', timeout: 60_000 });
  await workspace.locator('.network-matrix tbody tr').first().waitFor({ state: 'visible' });

  const matrixRows = workspace.locator('.network-matrix tbody tr');
  const initialMatrixCount = await matrixRows.count();
  assert.ok(initialMatrixCount > 0, `${studyId}: facility impact matrix is empty`);
  const firstFacilityName = (await matrixRows.first().locator('td').first().textContent())?.trim();
  assert.ok(firstFacilityName, `${studyId}: first facility row has no name`);
  const facilitySearch = workspace.getByRole('searchbox', { name: 'Search facilities' });
  await facilitySearch.fill(firstFacilityName);
  assert.ok(await matrixRows.count() >= 1, `${studyId}: facility name search returned no row`);
  assert.ok(((await matrixRows.first().textContent()) ?? '').includes(firstFacilityName));
  await facilitySearch.fill('');
  const impactFilter = workspace.getByRole('combobox', { name: 'Filter facility impacts' });
  await impactFilter.selectOption('disconnected');
  const disconnectedRows = await matrixRows.count();
  assert.ok(disconnectedRows <= initialMatrixCount);
  for (let index = 0; index < disconnectedRows; index++) {
    assert.equal(await matrixRows.nth(index).locator('[data-impact]').getAttribute('data-impact'), 'critical');
  }
  await impactFilter.selectOption('all');

  const candidates = workspace.locator('.network-candidate-list input[type="checkbox"]');
  await candidates.first().waitFor({ state: 'visible' });
  assert.ok(await candidates.count() >= 2, `${studyId}: fewer than two closure candidates loaded`);

  const firstCandidate = workspace.locator('.network-candidate-list label').first();
  const candidateText = await firstCandidate.locator('small').textContent();
  const wayId = candidateText?.match(/OSM way ([0-9]+)/)?.[1];
  assert.ok(wayId, `${studyId}: screened candidate did not expose its OSM way identity`);
  const search = workspace.getByRole('searchbox', { name: 'Search exposed road links' });
  await search.fill(wayId);
  const searchResults = workspace.locator('.network-candidate-list label');
  await searchResults.first().waitFor({ state: 'visible' });
  assert.ok(await searchResults.count() >= 1, `${studyId}: OSM way search returned no candidate`);
  assert.ok(((await searchResults.first().textContent()) ?? '').includes(`OSM way ${wayId}`));
  await search.fill('');
  return workspace;
}

try {
  await page.goto(baseUrl, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  await page.getByText('R-ACCESS · Transport resilience', { exact: true }).waitFor({ state: 'visible' });
  await page.getByRole('status').filter({ hasText: 'Workspace ready' }).first().waitFor({ state: 'visible' });

  for (const studyId of ['savar', 'bhayli']) {
    const workspace = await openOperations(studyId);

    const closureCount = workspace.locator(':scope > .network-kpis > div:nth-child(4) strong');
    const presetCount = async (label) => {
      const button = workspace.getByRole('button', { name: label, exact: true });
      await button.click();
      await page.waitForFunction((selectedLabel) => {
        const selected = Array.from(document.querySelectorAll('.network-condition-buttons button'))
          .find((item) => item.textContent?.trim() === selectedLabel);
        return selected?.getAttribute('aria-pressed') === 'true';
      }, label);
      return Number((await closureCount.textContent())?.trim());
    };
    const baselineCount = await presetCount('Baseline');
    const baselineScenarioDownloadPromise = page.waitForEvent('download');
    await workspace.getByRole('button', { name: 'Export scenario JSON' }).click();
    const baselineScenarioDownload = await baselineScenarioDownloadPromise;
    const baselineScenarioPath = await baselineScenarioDownload.path();
    assert.ok(baselineScenarioPath);
    const baselineScenario = JSON.parse(await readFile(baselineScenarioPath, 'utf8'));
    assert.equal(baselineScenario.scenario.conditionPreset, 'baseline');
    assert.equal(baselineScenario.depthScenario.assumedStandingWaterDepthMm, 0);
    const baselinePopulation = baselineScenario.populationReference?.activeScenario;
    assert.ok(baselinePopulation?.cellCount > 0, `${studyId}: baseline population cells were not recalculated`);
    assert.equal(baselinePopulation.closureReachable, baselinePopulation.baselineReachable);
    const localizedCount = await presetCount('Lower stress');
    const localizedImpacts = await workspace.locator('.network-matrix [data-impact="detour"], .network-matrix [data-impact="critical"]').count();
    const moderateCount = await presetCount('Moderate stress');
    const moderateImpacts = await workspace.locator('.network-matrix [data-impact="detour"], .network-matrix [data-impact="critical"]').count();
    const highCount = await presetCount('High stress');
    const highImpacts = await workspace.locator('.network-matrix [data-impact="detour"], .network-matrix [data-impact="critical"]').count();
    assert.equal(baselineCount, 0, `${studyId}: baseline must not close links`);
    assert.ok(localizedCount > 0, `${studyId}: localized preset selected no links`);
    assert.ok(moderateCount >= localizedCount, `${studyId}: moderate preset must not be weaker than localized`);
    assert.ok(highCount >= moderateCount, `${studyId}: high preset must not be weaker than moderate`);
    assert.ok(moderateImpacts >= localizedImpacts, `${studyId}: moderate stress must not improve facility access versus localized stress`);
    assert.ok(highImpacts >= moderateImpacts, `${studyId}: high stress must not improve facility access versus moderate stress`);
    assert.ok(highImpacts > 0, `${studyId}: high stress did not change any facility route`);
    const mostAffectedFacility = (await workspace.locator('.network-matrix tbody tr').first().locator('td').first().textContent())?.trim();
    assert.ok(mostAffectedFacility);
    await workspace.getByLabel('Facility destination').selectOption({ label: mostAffectedFacility });
    const routeStats = workspace.locator('.network-route-grid > .network-card:first-child .network-route-stats > div');
    const accessImpact = await routeStats.nth(2).innerText();
    assert.match(accessImpact, /Disconnected|\+/i, `${studyId}: most affected facility route did not change under high stress`);
    const depthSlider = workspace.getByLabel('Assumed standing-water depth');
    assert.equal(await depthSlider.inputValue(), '0', `${studyId}: depth scenario must default to neutral zero`);
    for (let step = 0; step < 10; step++) await depthSlider.press('ArrowRight');
    assert.equal(await depthSlider.inputValue(), '100');
    const highScenarioDownloadPromise = page.waitForEvent('download');
    await workspace.getByRole('button', { name: 'Export scenario JSON' }).click();
    const highScenarioDownload = await highScenarioDownloadPromise;
    const highScenarioPath = await highScenarioDownload.path();
    assert.ok(highScenarioPath);
    const highScenario = JSON.parse(await readFile(highScenarioPath, 'utf8'));
    assert.equal(highScenario.scenario.conditionPreset, 'high');
    assert.equal(highScenario.scenario.selectedClosureCount, highCount);
    assert.equal(highScenario.depthScenario.selectedExposedLinkCount, highCount);
    assert.equal(highScenario.depthScenario.assumedStandingWaterDepthMm, 100);
    assert.equal(highScenario.depthScenario.flowVelocityStatus, 'not-modelled');
    await depthSlider.press('End');
    await page.waitForFunction((count) => document.querySelector('.network-depth-controls small')?.textContent?.includes(`${count} screened impassable`), highCount);
    assert.equal(await depthSlider.inputValue(), '300');
    await depthSlider.press('Home');
    assert.equal(await depthSlider.inputValue(), '0');
    const highPopulation = highScenario.populationReference?.activeScenario;
    assert.ok(highPopulation?.cellCount > 0, `${studyId}: high-stress population cells were not recalculated`);
    assert.equal(highPopulation.cellCount, baselinePopulation.cellCount);
    assert.ok(highPopulation.closureReachable <= baselinePopulation.closureReachable, `${studyId}: high stress increased population reachability`);
    assert.ok(highPopulation.newlyUnreachable >= baselinePopulation.newlyUnreachable, `${studyId}: high stress reduced newly unreachable population`);
    await workspace.getByRole('button', { name: 'Baseline', exact: true }).click();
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
    assert.equal(report.schemaVersion, 4);
    assert.equal(report.depthScenario.localCalibrationStatus, 'not-calibrated');
    assert.equal(report.depthScenario.depthSource, 'scenario_assumption');
    assert.equal(report.studyArea.id, studyId);
    assert.equal(report.scenario.selectedClosureCount, 2);
    assert.equal(report.scenario.conditionPreset, 'manual');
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
