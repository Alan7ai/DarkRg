#nullable disable
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Runtime.InteropServices;

// Reads only the native owned copies produced by the fixed3032 hooks. It does
// not inspect freed gameplay inventory pointers after map travel or invoke APIs.
public static class TutorialSnapshotReader3035 {
 [DllImport("kernel32.dll",SetLastError=true)]static extern bool ReadProcessMemory(IntPtr h,IntPtr p,byte[] b,UIntPtr n,out UIntPtr got);
 static byte[] Read(IntPtr h,ulong at,int count){
  if(at<0x10000||count<0||count>1024*1024)throw new InvalidOperationException("Snapshot read bounds");
  byte[] bytes=new byte[count];UIntPtr got;if(!ReadProcessMemory(h,new IntPtr(unchecked((long)at)),bytes,(UIntPtr)count,out got)||got.ToUInt64()!=(ulong)count)throw new InvalidOperationException("Snapshot memory read incomplete");return bytes;
 }
 public static Dictionary<string,object> ReadInitialization3044(int pid,long ticks,ulong nonce){
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialSnapshotReader3032(pid,ticks,(h,b)=>{
   byte[] first=Read(h,b+0x1452c300,400),second=Read(h,b+0x1452c300,400);
   if(!first.SequenceEqual(second))throw new InvalidOperationException("Native initialization record changing");
   if(BitConverter.ToUInt64(first,0)==0)return new Dictionary<string,object>{{"status","not_captured"},{"complete",false}};
   if(BitConverter.ToUInt64(first,0)!=0x3434303354494e49UL||BitConverter.ToUInt64(first,8)!=nonce)throw new InvalidOperationException("Native initialization run mismatch");
   ulong baseStatus=BitConverter.ToUInt64(first,168),enumStatus=BitConverter.ToUInt64(first,216),psStatus=BitConverter.ToUInt64(first,264);
   return new Dictionary<string,object>{{"status","same_run_native_initialization"},{"complete",baseStatus==100&&enumStatus==100&&psStatus==100},
    {"baseCalls",BitConverter.ToUInt64(first,160)},{"baseStatus",baseStatus},{"basePawn","0x"+BitConverter.ToUInt64(first,176).ToString("x",CultureInfo.InvariantCulture)},
    {"baseBeforeLevel",BitConverter.ToUInt64(first,192)},{"baseAfterLevel",BitConverter.ToUInt64(first,200)},
    {"enumStatus",enumStatus},{"enumPawn","0x"+BitConverter.ToUInt64(first,224).ToString("x",CultureInfo.InvariantCulture)},
    {"psStatus",psStatus},{"psBeforeLevel",BitConverter.ToUInt64(first,288)},{"psAfterLevel",BitConverter.ToUInt64(first,296)},
    {"psSource","0x"+BitConverter.ToUInt64(first,280).ToString("x",CultureInfo.InvariantCulture)},
    {"userRecord","0x"+BitConverter.ToUInt64(first,328).ToString("x",CultureInfo.InvariantCulture)},
    {"userManager","0x"+BitConverter.ToUInt64(first,320).ToString("x",CultureInfo.InvariantCulture)},
    {"userBeforeLevel",BitConverter.ToUInt64(first,336)},{"userAfterLevel",BitConverter.ToUInt64(first,344)},
    {"userCallbacks",BitConverter.ToUInt64(first,352)},{"userCallbackCode",BitConverter.ToUInt64(first,312)}};
  });
 }
 public static Dictionary<string,object> ReadSource3053(int pid,long ticks,ulong nonce){
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialSnapshotReader3032(pid,ticks,(h,b)=>{
   byte[] bytes=Read(h,b+0x1452c500,592);
   if(BitConverter.ToUInt64(bytes,0)!=1||BitConverter.ToUInt64(bytes,8)!=nonce)throw new InvalidOperationException("Tutorial source route identity mismatch");
   return new Dictionary<string,object>{{"status",BitConverter.ToUInt64(bytes,40)},{"generation",BitConverter.ToUInt64(bytes,16)},
    {"characterRevision",BitConverter.ToUInt64(bytes,24)},{"equipmentRevision",BitConverter.ToUInt64(bytes,32)}};
  });
 }
 static Dictionary<string,object> EscapeObservation3084(IntPtr h,ulong b,ulong nonce){
  byte[] bytes=Read(h,b+0x1452c800,144);
  if(BitConverter.ToUInt64(bytes,0)==0)return new Dictionary<string,object>{{"status","edge_not_observed"}};
  if(BitConverter.ToUInt64(bytes,0)!=0x3438303358455454UL||BitConverter.ToUInt64(bytes,8)!=nonce)throw new InvalidOperationException("Escape observation identity mismatch");
  ulong calls=BitConverter.ToUInt64(bytes,16),completed=BitConverter.ToUInt64(bytes,104);
  if(calls!=completed||!bytes.SequenceEqual(Read(h,b+0x1452c800,144)))return new Dictionary<string,object>{{"status","edge_in_progress"}};
  return new Dictionary<string,object>{{"status","native_edge_returned"},{"calls",calls},{"completed",completed},{"accepted",BitConverter.ToUInt64(bytes,24)},
   {"interfaceObject","0x"+BitConverter.ToUInt64(bytes,32).ToString("x")},{"portalObject","0x"+BitConverter.ToUInt64(bytes,40).ToString("x")},
   {"accountMatches",BitConverter.ToUInt64(bytes,48)},{"pawn","0x"+BitConverter.ToUInt64(bytes,56).ToString("x")},
   {"pawnLiveBefore",BitConverter.ToUInt64(bytes,64)},{"pawnLiveAfter",BitConverter.ToUInt64(bytes,72)},
   {"componentBefore","0x"+BitConverter.ToUInt64(bytes,80).ToString("x")},{"componentAfter","0x"+BitConverter.ToUInt64(bytes,88).ToString("x")},
   {"finalStatus",BitConverter.ToUInt64(bytes,96)},{"candidatePawn","0x"+BitConverter.ToUInt64(bytes,112).ToString("x")},{"controller","0x"+BitConverter.ToUInt64(bytes,120).ToString("x")},{"initializationCalls",BitConverter.ToUInt64(bytes,128)},{"selectedCurrentPawn",BitConverter.ToUInt64(bytes,136)}};
 }
 // The first 64 native rows and both envelope offsets are unchanged.
 // Additional records are owned copies in the private RGL final frame only.
 static int FrameLength3745(byte[] frame,bool final){
  uint count=BitConverter.ToUInt32(frame,72),bag=BitConverter.ToUInt32(frame,76),equip=BitConverter.ToUInt32(frame,80);
  if((ulong)bag+equip!=count)throw new InvalidOperationException("Snapshot count coverage mismatch");
  if(count<=64)return 32856;
  if(!final||count>70||bag>50||equip>20||BitConverter.ToUInt32(frame,84)!=7u||
    BitConverter.ToUInt64(frame,8)!=100||BitConverter.ToUInt64(frame,0)==0||(frame[0]&1)!=0)
   throw new InvalidOperationException("Extended RGL final frame identity or capacity mismatch");
  return checked(88+(int)count*512);
 }
 public static Dictionary<string,object> ReadSnapshot(int pid,long ticks,ulong nonce,bool final){
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialSnapshotReader3032(pid,ticks,(h,b)=>{
   byte[] magic=Read(h,b+0x1452d000,16);ulong observedNonce=BitConverter.ToUInt64(magic,8);
   if(BitConverter.ToUInt64(magic,0)==0&&observedNonce==0)return new Dictionary<string,object>{{"status","not_captured"},{"complete",false}};
   if(BitConverter.ToUInt64(magic,0)!=0x31333033564e4954UL||observedNonce!=nonce)throw new InvalidOperationException("Snapshot run identity mismatch");
   ulong address=b+0x1452d010+(final?32856UL:0UL);byte[] bytes=Read(h,address,32856);
   ulong sequence=BitConverter.ToUInt64(bytes,0),status=BitConverter.ToUInt64(bytes,8);
   var answer=new Dictionary<string,object>{{"phase",final?"final":"entry"},{"sequence",final?2:1},{"nativeSequence",sequence},{"nativeStatus",status},{"complete",false},
    {"pawn","0x"+BitConverter.ToUInt64(bytes,32).ToString("x",CultureInfo.InvariantCulture)},
    {"world","0x"+BitConverter.ToUInt64(bytes,40).ToString("x",CultureInfo.InvariantCulture)},
    {"gameMode","0x"+BitConverter.ToUInt64(bytes,48).ToString("x",CultureInfo.InvariantCulture)},
    {"accountSession","0x"+BitConverter.ToUInt64(bytes,56).ToString("x",CultureInfo.InvariantCulture)}};
   if(final)answer["escapeObservation"]=EscapeObservation3084(h,b,nonce);
   if(sequence==0){answer["status"]="not_captured";return answer;}
   if((sequence&1)!=0)throw new InvalidOperationException("Snapshot capture in progress");
   if(status!=100){
    answer["status"]="native_capture_rejected";
    if(status==14){uint failed=BitConverter.ToUInt32(bytes,72),detail=BitConverter.ToUInt32(bytes,84);answer["failureInventory"]=(detail>>16)&32767;if((detail&0x80000000)!=0)answer["invalidNativeIndex"]=(int)(short)(detail&65535);else answer["slotAssociationCount"]=detail&65535;if(failed<64)answer["failureItemId"]=BitConverter.ToUInt64(bytes,88+(int)failed*512).ToString(CultureInfo.InvariantCulture);}
    return answer;
   }
   uint count=BitConverter.ToUInt32(bytes,72),bag=BitConverter.ToUInt32(bytes,76),equip=BitConverter.ToUInt32(bytes,80);
   int frameLength=FrameLength3745(bytes,final);
   if(frameLength!=bytes.Length){
    byte[] full=Read(h,address,frameLength);
    if(!bytes.SequenceEqual(full.Take(bytes.Length)))throw new InvalidOperationException("RGL final changed during extension read");
    bytes=full;
   }
   Func<ulong,int,byte[]> read=(at,n)=>Read(h,at,n);
   Func<ulong,string> names=raw=>{string name;if(!DndRuntimeInputGraphScanner.TryReadNativeFName(h,b,raw,out name))throw new InvalidOperationException("Native snapshot asset name unresolved");return name;};
   var items=new List<object>();uint actualBag=0,actualEquip=0;var ids=new HashSet<string>();
   for(int i=0;i<count;i++){
    byte[] row=new byte[0x200];Buffer.BlockCopy(bytes,88+i*0x200,row,0,row.Length);
    var item=TutorialItemDecoder3033.Item(row,read,names);if(!ids.Add((string)item["id"]))throw new InvalidOperationException("Duplicate native item UID");
    if(BitConverter.ToUInt32(row,8)==2)actualBag++;else actualEquip++;items.Add(item);
   }
   if(actualBag!=bag||actualEquip!=equip||!bytes.SequenceEqual(Read(h,address,frameLength))||!magic.SequenceEqual(Read(h,b+0x1452d000,16)))throw new InvalidOperationException("Snapshot changed or lost coverage during decoding");
   uint bindingFlags=BitConverter.ToUInt32(bytes,84);answer["characterBindingVerified"]=(bindingFlags&1)!=0;answer["controlledPawnVerified"]=(bindingFlags&2)!=0;
   answer["status"]="complete_owned_native_snapshot";answer["complete"]=true;answer["items"]=items;
   answer["playerKey"]=BitConverter.ToUInt32(bytes,64)+":"+BitConverter.ToUInt32(bytes,68)+":"+BitConverter.ToUInt64(bytes,32).ToString("x",CultureInfo.InvariantCulture);
   answer["worldKey"]=BitConverter.ToUInt64(bytes,40).ToString("x",CultureInfo.InvariantCulture)+":"+BitConverter.ToUInt64(bytes,48).ToString("x",CultureInfo.InvariantCulture);
   answer["pawn"]="0x"+BitConverter.ToUInt64(bytes,32).ToString("x",CultureInfo.InvariantCulture);
   answer["bagCount"]=bag;answer["equipCount"]=equip;answer["capturedAt"]=DateTime.UtcNow.ToString("o",CultureInfo.InvariantCulture);
   return answer;
  });
 }
}

