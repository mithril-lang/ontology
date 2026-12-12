import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {mkdtempSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';

const artifact = 'ontology/dodaf-v2-02.mith';
const git = (...args) => execFileSync('git', args, {encoding:'utf8'}).trim();
const other = git('rev-parse', ':README.md');
const baseline = git('write-tree');
for (const [path, mode, reason] of [
  ['ontology/.hidden/example.mts', '100644', /Unexpected entry/],
  ['sdk/generated.json', '100644', /Unexpected entry/],
  ['ontology/extra.mith', '100644', /Unexpected entry/],
  [artifact, '120000', /Unexpected entry/],
  [artifact, '100644', /Unreviewed ontology digest/],
  [artifact, null, /Missing files/],
]) {
  test('reject ' + path + ' mode ' + mode, () => {
    const dir = mkdtempSync(join(tmpdir(), 'ontology-test-'));
    const env = {...process.env, GIT_INDEX_FILE:join(dir, 'index')};
    try {
      execFileSync('git', ['read-tree', baseline], {env});
      const change = mode ? ['--add','--cacheinfo',mode,other,path] : ['--force-remove',path];
      execFileSync('git', ['update-index', ...change], {env});
      const result = spawnSync('python3', ['scripts/check_release.py'], {env,encoding:'utf8'});
      assert.equal(result.status, 1);
      assert.match(result.stderr, reason);
    } finally {
      rmSync(dir, {recursive:true,force:true});
    }
  });
}
