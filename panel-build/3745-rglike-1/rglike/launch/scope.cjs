'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const branch = '3745-rglike-1';
const candidate = 3745;
const compatibility = 3744;
const sourcePattern = /\.(?:cjs|mjs|js|json|py|py\.inc|ps1|cmd|ini|cpp|hpp|csv|tsv|sql|gvas|bin)$/;
const excluded = new Set(['baseline', 'coord', 'docs', 'evidence', 'fixtures', 'logs', 'node_modules', 'tests', 'tmp', '__pycache__']);

function verifyRoot(root) {
    assert.equal(path.basename(root), branch, 'Use the isolated ' + branch + ' root');
    assert.equal(path.basename(path.dirname(root)), 'candidates', 'Unexpected staging parent');
    assert.equal(fs.realpathSync.native(root).toLowerCase(), root.toLowerCase(), 'Candidate root is redirected');
}

function protectedSources(root) {
    verifyRoot(root);
    function collect(relative) {
        const directory = path.join(root, relative);
        assert.equal(fs.realpathSync.native(directory).toLowerCase(), directory.toLowerCase(),
            'Redirected Roguelike source directory: ' + relative);
        return fs.readdirSync(directory, {withFileTypes: true}).flatMap(entry => {
            if (entry.name.startsWith('.') || excluded.has(entry.name)) return [];
            const child = relative + '/' + entry.name;
            if (child === 'rglike/tools/fork.cjs') return [];
            if (relative === 'rglike/secret_audit') {
                if (entry.isDirectory() && ['bin', 'obj'].includes(entry.name)) return [];
                if (entry.isFile() && /\.(?:cs|csproj)$/.test(entry.name)) return [child];
            }
            assert(!entry.isSymbolicLink(), 'Redirected Roguelike source: ' + child);
            if (entry.isDirectory()) return collect(child);
            if (entry.isFile() && relative === 'rglike/ui_art' && entry.name.endsWith('.png')) return [child];
            if (!entry.isFile() || !sourcePattern.test(entry.name) || /\.(?:test|spec)\.[cm]?js$/.test(entry.name)) return [];
            return [child];
        });
    }
    return collect('rglike').sort();
}

module.exports = {branch, candidate, compatibility, verifyRoot, protectedSources};
