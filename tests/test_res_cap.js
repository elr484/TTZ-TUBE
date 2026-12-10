// TTZ-TUBE resolution cap tests (v1.18.3). Run: node tests/test_res_cap.js
// Pulls the real cap functions out of dist/userScript.js (between the v1.18.3 banner and window.__ttzResCap) and runs them
// with a fake localStorage, so the shipped code is what gets tested.
const fs = require('fs');
const path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'dist', 'userScript.js'), 'utf8');
const a = src.indexOf('  function ttzPcAllow1440() {');
const b = src.indexOf('  window.__ttzResCap = ttzResCap;');
if (a < 0 || b < 0) { console.error('cap code not found'); process.exit(1); }
const code = src.slice(a, b);

function makeEnv(store, cfg) {
  const localStorage = {
    getItem: (k) => (k in store ? store[k] : null),
    setItem: (k, v) => { store[k] = String(v); },
  };
  const ttzReadCfg = () => cfg || {};
  const f = new Function('localStorage', 'ttzReadCfg', code + '\nreturn { ttzResCap, ttzCapDecision };');
  return f(localStorage, ttzReadCfg);
}
let pass = 0, fail = 0;
function eq(name, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (ok) pass++; else fail++;
  console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : '  got=' + JSON.stringify(got) + ' want=' + JSON.stringify(want)));
}
const ladder = [
  { quality: 'hd2160', qualityLabel: '2160p' }, { quality: 'hd1440', qualityLabel: '1440p' },
  { quality: 'hd1080', qualityLabel: '1080p60' }, { quality: 'hd720', qualityLabel: '720p' }, { quality: 'large', qualityLabel: '480p' },
];
const ladder1080 = ladder.filter((d) => d.quality !== 'hd2160' && d.quality !== 'hd1440');
const low = [{ quality: 'medium', qualityLabel: '360p' }];

// --- which cap applies ---
eq('default (no PC setting, TV settings Auto) -> 1080p', makeEnv({}, { preferredVideoQuality: 'auto' }).ttzResCap(), { max: 1080, source: 'default' });
eq('default (nothing stored at all) -> 1080p', makeEnv({}, {}).ttzResCap(), { max: 1080, source: 'default' });
eq('PC opt-in ON -> 1440p', makeEnv({ ttz_pc_allow_1440p: '1' }, {}).ttzResCap(), { max: 1440, source: 'mobile' });
eq('PC opt-in OFF beats TV settings 1440p -> 1080p', makeEnv({ ttz_pc_allow_1440p: '0' }, { preferredVideoQuality: '1440p' }).ttzResCap(), { max: 1080, source: 'mobile' });
eq('TV settings 1440p (PC never set) -> 1440p', makeEnv({}, { preferredVideoQuality: '1440p' }).ttzResCap(), { max: 1440, source: 'tv-settings' });

// --- decisions ---
const D = makeEnv({}, {}).ttzCapDecision;
eq('cap 1080, playing 1440 -> pin 1080p60', D(ladder, 1080, 1440, ''), { action: 'fix', quality: 'hd1080', height: 1080 });
eq('cap 1080, playing 2160 -> pin 1080p60', D(ladder, 1080, 2160, ''), { action: 'fix', quality: 'hd1080', height: 1080 });
eq('cap 1080, playing 1080 -> nothing', D(ladder, 1080, 1080, ''), { action: 'none', why: 'within-cap' });
eq('cap 1080, viewer picked 720 by hand -> nothing', D(ladder, 1080, 720, ''), { action: 'none', why: 'within-cap' });
eq('cap 1440 (opt-in), playing 1440 -> nothing (1440p allowed)', D(ladder, 1440, 1440, ''), { action: 'none', why: 'within-cap' });
eq('cap 1440 (opt-in), playing 2160 -> pin 1440p', D(ladder, 1440, 2160, ''), { action: 'fix', quality: 'hd1440', height: 1440 });
eq('opt-in turned ON after we pinned 1080 -> release to automatic', D(ladder, 1440, 1080, 'hd1080'), { action: 'release' });
eq('our 1080 pin, cap still 1080 -> keep', D(ladder, 1080, 1080, 'hd1080'), { action: 'none', why: 'within-cap' });
eq('video only offers up to 1080 -> nothing', D(ladder1080, 1080, 1080, ''), { action: 'none', why: 'within-cap' });
eq('low ladder only (360p) -> never pin', D(low, 1080, 360, ''), { action: 'none', why: 'no-hd-below-cap' });
eq('no ladder yet -> nothing', D([], 1080, 1440, ''), { action: 'none', why: 'no-ladder' });

// --- shipped wiring ---
eq('boot/status report carries the cap', /ttz_max_res: c\.max, ttz_cap_source: c\.source/.test(src), true);
eq('PC setting read from the filter answer', /cfg\.ttz_allow_1440p === 'boolean'|typeof cfg\.ttz_allow_1440p === 'boolean'/.test(src), true);
eq('no setPlaybackQualityRange call in the cap code', /setPlaybackQualityRange\(/.test(code), false);
eq('cap never reloads the page', /location\.reload/.test(code), false);
console.log('RESULT ' + pass + ' / ' + (pass + fail));
process.exit(fail ? 1 : 0);
