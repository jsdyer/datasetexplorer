import {test} from 'node:test';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

test('catalogue integrity checks on synthetic exports', () => {
  execFileSync('python3', ['-m', 'unittest', 'discover', '-s', 'tests'], {
    cwd: fileURLToPath(new URL('../', import.meta.url)), stdio: 'inherit'
  });
});
