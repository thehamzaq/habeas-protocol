// Smoke test for the TypeScript client. Needs Node ≥22.18, which imports
// .ts files directly.
//
// Run:   node clients/typescript/smoke.mjs
//
// Skips gracefully if the API isn't reachable on 127.0.0.1:5544.

import { createServer } from 'node:http';

import { HabeasClient, HabeasError, ValidationError, AdminModeRequired } from './habeas.ts';

let pass = 0, fail = 0;
function check(label, ok, detail = '') {
  if (ok) { pass++; console.log(`  ✓ ${label}`); }
  else    { fail++; console.log(`  ✗ ${label}${detail ? '  — ' + detail : ''}`); }
}

const c = new HabeasClient();

// Skip cleanly if the API isn't up.
try {
  const h = await c.health();
  check('health → ok', h.status.ok === true);
} catch (e) {
  console.log(`(API not reachable: ${e.message}) — skipping smoke test.`);
  process.exit(0);
}

// corpus
const j = await c.judgments({ tribunal: 'ADGM', limit: 3 });
check('judgments({tribunal:ADGM,limit:3}) ≤ 3 rows', j.length <= 3 && j.length > 0);
check('every ADGM row has tribunal === "ADGM Courts"', j.every(r => r.tribunal === 'ADGM Courts'));

const tm = await c.tribunalMeans();
check('tribunalMeans() includes DIFC, ADGM, SICC',
      ['DIFC','ADGM','SICC'].every(c => tm.some(m => m.tribunal_code === c)));

// rule library
const mods = await c.ruleModules();
check('ruleModules() ≥ 12', mods.length >= 12);
check('rule library includes sg_iaa_s_31', mods.some(m => m.module === 'sg_iaa_s_31'));

const cs = await c.certificationStates();
check('certificationStates() returns dict ≥ 12', Object.keys(cs).length >= 12);
const allValid = Object.values(cs).every(m =>
  ['draft','submitted','reviewed','certified','deprecated'].includes(m.certification?.state));
check('every certification state is in the spec enum', allValid);

// rule execution
const out = await c.ruleRun('difc_rdc_part_38', 'StandardBasisAssessment', {
  claim: { hours_worked: '24', hourly_rate_aed: '250', reasonable_disbursements_aed: '1121.75' }
}, { source_label: 'ts_smoke' });
check('ruleRun(difc_rdc_part_38) → total_aed === 7121.75',
      Math.abs(out.award.total_aed - 7121.75) < 0.01,
      JSON.stringify(out));

// validate (positive)
try {
  const v = await c.ruleValidate(
    '## tiny\n```catala\ndeclaration scope Tiny:\n  output y content boolean\n\nscope Tiny:\n  definition y equals true\n```\n'
  );
  check('ruleValidate(valid) → ok', v.ok === true);
} catch (e) {
  check('ruleValidate(valid) → ok', false, e.message);
}

const cov = await c.corpusCoverage();
check('corpusCoverage() has one row per tribunal', cov.length === 3);

// validate (negative)
let raised = false;
try {
  await c.ruleValidate(
    '## broken\n```catala\ndeclaration scope Foo:\n  output y content decimal\n\nscope Foo:\n  definition y equals 1.0 ** 2.0\n```\n'
  );
} catch (e) {
  raised = e instanceof ValidationError;
}
check('ruleValidate(broken) raises ValidationError', raised);

// admin gate. The source does not typecheck, so a server that does run in
// admin mode refuses it and nothing is written to rules/.
let adminRaised = false;
try {
  await c.ruleSave('sandbox_test_smoke.catala_en',
    '## test\n```catala\ndeclaration scope X:\n  output y content boolean\n\nscope X:\n  definition y equals 1.0 ** 2.0\n```\n');
} catch (e) {
  adminRaised = e instanceof AdminModeRequired && e.status === 403;
}
check('ruleSave without admin mode → AdminModeRequired', adminRaised);

// a server that never answers
const slow = createServer(() => {});
await new Promise(r => slow.listen(0, '127.0.0.1', r));
let timedOut = false;
try {
  await new HabeasClient({ baseUrl: `http://127.0.0.1:${slow.address().port}`, timeoutMs: 200 }).health();
} catch (e) {
  timedOut = e instanceof HabeasError;
}
slow.close();
slow.closeAllConnections();
check('a silent server times out as HabeasError', timedOut);

// routing
const route = await c.conflictRoute({
  forum: 'SICC',
  originating_forum: 'FOREIGN_ARBITRAL_TRIBUNAL',
  claim_type: 'arbitration_recognition',
});
check('conflictRoute(foreign → SICC) recognition chain hits sg_iaa_s_31',
      route.recognition_chain.some(r => r.module === 'sg_iaa_s_31'));

// ingest
const ig = await c.ingest(
  'DIFC Digital Economy Court — DEC 001/2025 Techteryx Ltd v IG Limited dated 3 April 2026. USD 46 million ordered.'
);
check('ingest() extracts case_no DEC 001/2025', ig.case_no === 'DEC 001/2025');
check('ingest() extracts tribunal DIFC Courts', ig.tribunal === 'DIFC Courts');

console.log(`\n${pass}/${pass + fail} TS smoke checks passed`);
process.exit(fail > 0 ? 1 : 0);
