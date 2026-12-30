'use strict';
// Keep the inventory runtime's V8 cache independent of optional host CPU
// instructions. The 3D game runs in a different process with its own settings.
module.exports = ['--no-lazy','--no-flush-bytecode','--no-warnings', ...[
    'sse3','ssse3','sse4-1','sse4-2','sahf','avx','avx2','avx-vnni','avx-vnni-int8',
    'fma3','f16c','bmi1','bmi2','lzcnt','popcnt'
].map(feature=>'--no-enable-'+feature)];
