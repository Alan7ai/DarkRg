'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {randomUUID} = require('node:crypto');
const {test} = require('node:test');

test('private service and controller use the same mutex, contention and exceptions always release it',
    {skip: process.platform !== 'win32', timeout: 25000}, async () => {
        const dir = fs.mkdtempDisposableSync(path.join(__dirname, '.lock-check-'));
        try {
            const read = name => fs.readFileSync(path.join(__dirname, '../../launch/', name), 'utf8');
            const file = 'Hold-Profile3745.ps1';
            const mutex = 'Local\\DND-Manual-Game-Launcher';
            const source = read(file);
            const launcher = fs.readFileSync(path.resolve(__dirname, '../../../runtime/Start-Floor3744.ps1'), 'utf8');
            assert(launcher.includes(mutex));
            assert.equal(source.split(mutex).length, 2);
            // No test ever takes the real launcher's mutex.
            fs.writeFileSync(path.join(dir.path, file), source.replace(mutex, 'Local\\DND-Isolated-Test-' + randomUUID()));
            const helper = path.join(dir.path, 'profile-lock.cjs');
            fs.writeFileSync(helper, read('profile-lock.cjs'));
            const {withProfileLock} = require(helper);
            const pwsh = path.resolve(__dirname, '../../../../../tools/portable/powershell-7.6.9/pwsh.exe');
            assert(fs.statSync(pwsh).isFile());
            let visited = 0;
            const result = await withProfileLock(pwsh, async signal => {
                visited++;
                assert.equal(signal.aborted, false);
                await assert.rejects(withProfileLock(pwsh, async () => { visited++; }), /Another DND controller/);
                return 'owner';
            });
            assert.equal(result, 'owner');
            assert.equal(visited, 1);
            await assert.rejects(withProfileLock(pwsh, async () => { throw new Error('test error'); }), /test error/);
            assert.equal(await withProfileLock(pwsh, async () => 'available'), 'available');
            await assert.rejects(withProfileLock(path.join(dir.path, 'absent.exe'), async () => { visited++; }), /ENOENT/);
            assert.equal(visited, 1);
        } finally {
            assert.equal(path.dirname(dir.path), __dirname);
            dir.remove();
        }
    });
