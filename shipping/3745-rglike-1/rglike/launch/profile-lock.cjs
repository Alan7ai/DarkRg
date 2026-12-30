'use strict';

const {spawn} = require('node:child_process');
const path = require('node:path');

async function withProfileLock(pwsh, action) {
    const holder = spawn(pwsh, [
        '-NoProfile', '-NonInteractive', '-File', path.join(__dirname, 'Hold-Profile3745.ps1'),
    ], {stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true});
    let result = '', errors = '', closed = false;
    const controller = new AbortController();
    const ended = new Promise(resolve => {
        holder.once('error', error => { errors = error.message; resolve(); });
        holder.once('close', () => { closed = true; controller.abort(); resolve(); });
    });
    holder.stderr.on('data', piece => { errors = (errors + piece).slice(-2048); });
    holder.stdin.on('error', error => { errors = error.message; controller.abort(); });
    try {
        const acquired = new Promise(resolve => holder.stdout.on('data', piece => {
            result += piece;
            if (result.includes('\n')) resolve(result.trim() === 'acquired');
        }));
        if (!await Promise.race([acquired, ended]) || closed || controller.signal.aborted) {
            throw new Error(errors.trim() || 'Unable to acquire the private profile lock');
        }
        const outcome = await action(controller.signal);
        if (closed || controller.signal.aborted) throw new Error('Private profile lock lost');
        return outcome;
    } finally {
        holder.stdin.end();
        await ended;
    }
}

module.exports = {withProfileLock};
