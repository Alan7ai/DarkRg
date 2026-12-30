'use strict';
const crypto=require('node:crypto');
//3102: native63E4780 uses signed64 <= INT32_MAX; native6A5D010
//remaps such IDs through User4C0. Persistent IDs must avoid that namespace.
function temporaryNativeItemId(id){
 if(typeof id!=='string'||! /^(0|[1-9][0-9]*)$/.test(id))return false;
 const value=BigInt(id);
 return value>0n&&value<0xffffffffffffffffn&&BigInt.asIntN(64,value)<=0x7fffffffn;
}
function allocatePersistentItemId(exists){
 for(let attempt=0;attempt<32;attempt++){
  const value=crypto.randomBytes(8).readBigUInt64BE()&0x7fffffffffffffffn;
  if(value>0x7fffffffn&&!exists(value.toString()))return value.toString();
 }
 throw new Error('Persistent item identity allocation exhausted');
}
module.exports={temporaryNativeItemId,allocatePersistentItemId};
