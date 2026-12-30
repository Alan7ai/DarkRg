'use strict';
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const test=require('node:test');
const project=path.resolve(__dirname,'../../../../..');

test('C# final frame accepts at most six additional RGL owned rows, no widening at entry',()=>{
    const result=execFileSync('pwsh.exe',['-NoProfile','-File',path.join(__dirname,'check_reader.ps1')],{encoding:'utf8'});
    assert.match(result,/6864 final\/entry/);
});
test('C++ final frame checks the 64+6 bound and the exact consumed single-room lease',()=>{
    const dir=fs.mkdtempDisposableSync(path.join(__dirname,'.bounds-'));
    try {
        const binary=path.join(dir.path,'shape-test.exe');
        const env={...process.env,ZIG_GLOBAL_CACHE_DIR:path.join(dir.path,'global'),ZIG_LOCAL_CACHE_DIR:path.join(dir.path,'local')};
        execFileSync(path.join(project,'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'),
            ['c++','-std=c++17','-O1','-nostdlib++',path.join(__dirname,'check_scope.cpp'),'-o',binary],{env});
        assert.match(execFileSync(binary,{encoding:'utf8'}),/1944 C\+\+ admission/);
    } finally {
        dir.remove();
    }
});
