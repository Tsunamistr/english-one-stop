import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// Route table regression: hubs, subpages, redirects, and removed legacy routes.
const routerPath = fileURLToPath(new URL('../src/router.ts', import.meta.url))
const source = readFileSync(routerPath, 'utf8')
const paths = [...source.matchAll(/path: '([^']+)'/g)].map(match => match[1])
const expectations = ['/', '/library', '/subjective', '/practice/:id', '/wrong', '/wrong/:unitId/analysis', '/vocabulary', '/vocabulary/study', '/vocabulary/daily-study', '/imports', '/reading', '/assistant', '/settings', '/settings/backup', '/settings/model', '/settings/vocabulary', '/settings/updates', '/settings/diagnostics', '/trash', '/help', '/updates']
for (const expected of expectations) {
  assert.ok(paths.includes(expected), `missing route: ${expected}`)
}
for (const removed of ['/settings/sync', '/remote-question-banks']) {
  assert.ok(!paths.includes(removed), `removed route still present: ${removed}`)
}
assert.ok(/path: '\/settings', component: SettingsHubView/.test(source), 'hub path binding')
assert.ok(/path: '\/settings\/model', component: SettingsView/.test(source), 'model path binding')
assert.ok(/path: '\/settings\/backup', component: BackupView/.test(source), 'backup subpage binding')
assert.ok(/path: '\/settings\/updates', component: UpdatesSettingsView/.test(source), 'updates subpage binding')
assert.ok(/path: '\/settings\/diagnostics', component: DiagnosticsSettingsView/.test(source), 'diagnostics subpage binding')
assert.ok(/path: '\/updates', redirect: '\/settings\/updates'/.test(source), 'legacy /updates redirects to updates subpage')
console.log('settings-routes ok:', paths.join(' '))
