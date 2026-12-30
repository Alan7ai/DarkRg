'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {gzipSync} = require('node:zlib');

// Build only. Use the pinned Node distribution's parser to preserve literals,
// token boundaries and automatic semicolon insertion while dropping comments.
let parser;
function productionSource(source, name) {
  if (!parser) {
    try { parser = require('acorn'); }
    catch {
      const bundled = process.binding('natives')['internal/deps/acorn/acorn/dist/acorn'];
      if (!bundled) throw Error('Build requires Acorn or the Node 24 distribution');
      parser = {};
      vm.compileFunction(bundled, ['exports','module'])(parser, {exports:parser});
    }
  }
  source = source.replace(/^\uFEFF/, '');
  let at = 0, out = '';
  try {
    parser.parse(source, {ecmaVersion:'latest', allowReturnOutsideFunction:true,
      allowHashBang:true, onComment(block, text, start, end) {
        out += source.slice(at, start) + (block && /[\r\n\u2028\u2029]/.test(text) ? '\n' : ' ');
        at = end;
      }});
    out += source.slice(at);
    vm.compileFunction(out, ['exports','require','module','__filename','__dirname'], {filename:name});
    return out;
  } catch (e) { throw new Error(name + ' ' + e.message, {cause:e}); }
}

// Self-contained CommonJS entry. Only its local require sees the resource
// overlay. Native modules and all writes keep the host filesystem unchanged.
function run(bundle, entry, root, userData) {
  'use strict';
  const native = require('node:module');
  const fs = require('node:fs');
  const path = require('node:path');
  const vm = require('node:vm');
  const threads = require('node:worker_threads');
  const {fileURLToPath} = require('node:url');
  const normalize = p => path.normalize(p).toLowerCase();
  const files = new Map();
  const dirs = new Map([[normalize(root), new Map()]]);
  const cache = Object.create(null);
  const lookup = p => {
    if (Buffer.isBuffer(p)) p = p.toString();
    if (p instanceof URL) p = fileURLToPath(p);
    return typeof p === 'string' ? normalize(path.resolve(p)) : '';
  };
  for (const [name, content, code] of bundle) {
    const filename = path.resolve(root, name);
    files.set(normalize(filename), {filename, name, content, code});
    for (let f = filename; f !== root; f = path.dirname(f)) {
      const parent = path.dirname(f), key = normalize(parent);
      if (!dirs.has(key)) dirs.set(key, new Map());
      dirs.get(key).set(path.basename(f).toLowerCase(), {name:path.basename(f), parentPath:parent, directory:f !== filename});
      if (parent === f) throw Error('Invalid package path');
    }
  }
  const binary = f => Buffer.from(f.code ? f.content.cache : f.content);
  const encoding = opts => typeof opts === 'string' ? opts : opts?.encoding;
  function dirent(item) {
    return Object.assign(Object.create(fs.Dirent.prototype), item, {
      isFile:()=> !item.directory, isDirectory:()=>item.directory, isSymbolicLink:()=>false,
      isFIFO:()=>false, isSocket:()=>false, isBlockDevice:()=>false, isCharacterDevice:()=>false
    });
  }
  const io = Object.create(fs);
  io.existsSync = p => files.has(lookup(p)) || dirs.has(lookup(p)) || fs.existsSync(p);
  io.readFileSync = (p, opts) => {
    const file = files.get(lookup(p));
    if (!file) return fs.readFileSync(p, opts);
    const buf = binary(file), enc = encoding(opts);
    return enc ? buf.toString(enc) : buf;
  };
  for (const method of ['statSync','lstatSync']) {
    io[method] = (p, opts) => {
      const key = lookup(p), file = files.get(key);
      if (!file && (!dirs.has(key) || fs.existsSync(p))) return fs[method](p, opts);
      const stat = fs.statSync(root, opts);
      const n = opts?.bigint ? BigInt : Number;
      stat.mode = n(file ? 0o100444 : 0o40555);
      stat.size = n(file ? (file.code ? file.content.cache.length : file.content.length) : 0);
      return stat;
    };
  }
  io.realpathSync = (p, opts) => {
    const key = lookup(p), file = files.get(key);
    if (!file && (!dirs.has(key) || fs.existsSync(p))) return fs.realpathSync(p, opts);
    const real = file?.filename ?? dirs.get(key).values().next().value.parentPath;
    return encoding(opts) === 'buffer' ? Buffer.from(real) : real;
  };
  io.realpathSync.native = io.realpathSync;
  io.readdirSync = (p, opts) => {
    const children = dirs.get(lookup(p));
    if (!children) return fs.readdirSync(p, opts);
    const merged = new Map();
    if (fs.existsSync(p)) for (const d of fs.readdirSync(p, {withFileTypes:true})) merged.set(d.name.toLowerCase(), d);
    for (const [key, item] of children) merged.set(key, dirent(item));
    const result = [];
    function visit(nodes, prefix) {
      for (const d of nodes) {
        const name = path.join(prefix, d.name);
        if (opts?.recursive && d.isDirectory()) visit(io.readdirSync(path.join(d.parentPath, d.name), {withFileTypes:true}), name);
        if (encoding(opts) === 'buffer') {
          if (opts?.withFileTypes) d.name = Buffer.from(d.name);
          result.push(opts?.withFileTypes ? d : Buffer.from(name));
        } else result.push(opts?.withFileTypes ? d : name);
      }
    }
    visit([...merged.values()].sort((a,b)=>a.name.localeCompare(b.name)), '');
    return result;
  };
  const workerAPI = Object.create(threads);
  workerAPI.workerData = userData;
  workerAPI.Worker = class extends threads.Worker {
    constructor(file, options = {}) {
      const record = !options.eval && files.get(lookup(file));
      if (!record?.code) { super(file, options); return; }
      const script = '(' + run.toString() + ')(...require("node:worker_threads").workerData)';
      super(script, {...options, eval:true, workerData:[bundle, record.name, root, options.workerData]});
    }
  };
  function resolveFile(p, depth = 0) {
    for (const ext of ['', '.js', '.json', '.cjs']) {
      const record = files.get(normalize(p + ext));
      if (record) return record;
    }
    if (depth > 8 || !dirs.has(normalize(p))) return;
    const pkg = files.get(normalize(path.join(p, 'package.json')));
    if (pkg) {
      const main = JSON.parse(binary(pkg).toString().replace(/^\uFEFF/,'')).main;
      if (main) {
        const target = resolveFile(path.resolve(p, main), depth+1);
        if (target) return target;
      }
    }
    return resolveFile(path.join(p,'index'), depth+1);
  }
  let main;
  function load(file, parent) {
    const {filename, code, content} = file;
    if (cache[filename]) return cache[filename].exports;
    const dir = path.dirname(filename);
    const mod = new native.Module(filename, parent);
    if (!parent) { main = mod; mod.id = '.'; }
    mod.filename = filename;
    mod.path = dir;
    const disk = native.createRequire(filename);
    mod.paths = disk.resolve.paths('package') || [];
    function find(id) {
      if (native.isBuiltin(id)) return;
      if (path.isAbsolute(id) || /^\.{1,2}([\\/]|$)/.test(id)) return resolveFile(path.resolve(dir,id));
      for (const p of mod.paths) {
        const match = resolveFile(path.join(p, id));
        if (match) return match;
      }
    }
    function local(id) {
      if (id === 'fs' || id === 'node:fs') return io;
      if (id === 'worker_threads' || id === 'node:worker_threads') return workerAPI;
      const target = find(id);
      if (target) return load(target, mod);
      if (native.isBuiltin(id)) return disk(id);
      throw Error('Missing bundled component ' + id);
    }
    local.resolve = (id, opts) => find(id)?.filename ?? disk.resolve(id, opts);
    local.resolve.paths = disk.resolve.paths;
    local.cache = cache;
    local.main = main;
    mod.require = local;
    cache[filename] = mod;
    try {
      if (code) {
        const fn = vm.compileFunction(' '.repeat(content.length), ['exports','require','module','__filename','__dirname'],
           {filename:file.name, cachedData:Buffer.from(content.cache)});
        if (fn.cachedDataRejected !== false) throw Error('Runtime version mismatch for '+file.name);
        fn.call(mod.exports, mod.exports, local, mod, filename, dir);
      } else if (/\.json$/i.test(filename)) {
        mod.exports = JSON.parse(binary(file).toString().replace(/^\uFEFF/,''));
      } else { throw Error('Unsupported module ' + filename); }
      mod.loaded = true;
      return mod.exports;
    } catch (e) { delete cache[filename]; throw e; }
  }
  const start = files.get(normalize(path.resolve(root, entry)));
  process.argv[1] = start.filename;
  load(start, null);
}

function build({modules, data, entry = 'player/main.cjs', output}) {
  const bundle = [], names = new Set(), dirs = new Set();
  if (!modules.has(entry) || !path.isAbsolute(output)) throw Error('Missing entry or absolute output');
  for (const map of [modules, data]) for (const [key, value] of map) {
    if (!key || /[\\:\0]/.test(key) || key.split('/').some(x=>!x || x==='.' || x==='..')) throw Error('Invalid package path ' + key);
    const name = key.toLowerCase();
    if (dirs.has(name) || names.has(name)) throw Error('Duplicate package path ' + key);
    names.add(name);
    for (let d=path.posix.dirname(name); d!=='.'; d=path.posix.dirname(d)) {
      if (names.has(d)) throw Error('Package directory conflict ' + key);
      dirs.add(d);
    }
    const code = map === modules;
    if (code) {
      if (!process.execArgv.includes('--no-lazy') || !process.execArgv.includes('--no-flush-bytecode'))
        throw Error('Compile all functions with the player runtime flags');
      const body = productionSource(value,key);
      const compiled = vm.compileFunction(body, ['exports','require','module','__filename','__dirname'],
        {filename:key, produceCachedData:true});
      if (!compiled.cachedDataProduced || !compiled.cachedData.length) throw Error('No compiled module for '+key);
      bundle.push([key, {length:body.length,cache:compiled.cachedData}, true]);
    } else bundle.push([key,value,false]);
  }
  const v8 = require('node:v8');
  const bytes = gzipSync(v8.serialize({version:v8.cachedDataVersionTag(),entry,bundle}), {level:9});
  fs.mkdirSync(path.dirname(output), {recursive:true});
  fs.writeFileSync(output, bytes);
  return {modules:modules.size, data:data.size, bytes:bytes.length};
}
function loader() {
  return productionSource([
    "'use strict';",
    "const v8=require('node:v8');",
    "const data=v8.deserialize(require('node:zlib').gunzipSync(require('node:fs').readFileSync(require('node:path').join(require('node:path').dirname(process.execPath),'World.bin'))));",
    "if (data.version!==v8.cachedDataVersionTag()) throw Error('Runtime mismatch');",
    '(' + run.toString() + ')(data.bundle,data.entry,process.cwd(),null);'
  ].join('\n'), 'reader');
}
module.exports = {build,loader};
