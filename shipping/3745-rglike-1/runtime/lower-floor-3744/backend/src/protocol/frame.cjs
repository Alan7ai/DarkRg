'use strict';
const HEADER_BYTES=8,MAX_FRAME_BYTES=1024*1024;
class FrameDecoder{
 constructor({maxFrameBytes=MAX_FRAME_BYTES}={}){this.max=maxFrameBytes;this.header=Buffer.alloc(HEADER_BYTES);this.headerUsed=0;this.payload=null;this.payloadUsed=0;this.command=null;}
 push(chunk){return [...this.iterate(chunk)];}
 *iterate(chunk){if(!Buffer.isBuffer(chunk))throw new Error('TCP input must be a Buffer');let offset=0;while(offset<chunk.length){if(this.payload===null){const n=Math.min(HEADER_BYTES-this.headerUsed,chunk.length-offset);chunk.copy(this.header,this.headerUsed,offset,offset+n);offset+=n;this.headerUsed+=n;if(this.headerUsed<HEADER_BYTES)continue;const total=this.header.readUInt32LE(0);if(total<HEADER_BYTES||total>this.max)throw new Error('Invalid TCP total length');this.command=this.header.readUInt16LE(4);this.unknown=this.header.readUInt16LE(6);this.payload=Buffer.alloc(total-HEADER_BYTES);this.payloadUsed=0;}const n=Math.min(this.payload.length-this.payloadUsed,chunk.length-offset);if(n){chunk.copy(this.payload,this.payloadUsed,offset,offset+n);offset+=n;this.payloadUsed+=n;}if(this.payloadUsed===this.payload.length){const frame={commandId:this.command,unknown:this.unknown,body:this.payload};this.headerUsed=0;this.payload=null;this.payloadUsed=0;this.command=null;yield frame;}}}
}
function encodeFrame(commandId,body,unknown=0){if(!Number.isInteger(commandId)||commandId<0||commandId>65535||!Number.isInteger(unknown)||unknown<0||unknown>65535||!Buffer.isBuffer(body)||body.length+HEADER_BYTES>MAX_FRAME_BYTES)throw new Error('Invalid TCP output frame');const frame=Buffer.alloc(HEADER_BYTES+body.length);frame.writeUInt32LE(frame.length,0);frame.writeUInt16LE(commandId,4);frame.writeUInt16LE(unknown,6);body.copy(frame,HEADER_BYTES);return frame;}
module.exports={HEADER_BYTES,MAX_FRAME_BYTES,FrameDecoder,encodeFrame};
















