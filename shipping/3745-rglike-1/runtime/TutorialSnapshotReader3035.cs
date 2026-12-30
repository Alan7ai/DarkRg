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
 public static Dictionary<string,object> ReadMonsterClass3183(int pid,long ticks){
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialSnapshotReader3032(pid,ticks,(h,b)=>{
   var data=Read(h,b+0x1452ca00,80);
   if(!data.SequenceEqual(Read(h,b+0x1452ca00,80)))throw new InvalidOperationException("Monster class selection changing");
   return new Dictionary<string,object>{
    {"calls",BitConverter.ToUInt64(data,0)},{"matched",BitConverter.ToUInt64(data,8)},
    {"guardman",BitConverter.ToUInt64(data,16)},{"swordman",BitConverter.ToUInt64(data,24)},
    {"livingArmor",BitConverter.ToUInt64(data,32)},{"mimic",BitConverter.ToUInt64(data,40)},
    {"lastConfiguredClass","0x"+BitConverter.ToUInt64(data,48).ToString("x")},
    {"lastTutorialClass","0x"+BitConverter.ToUInt64(data,56).ToString("x")},
    {"lastReturnedClass","0x"+BitConverter.ToUInt64(data,64).ToString("x")},
    {"thread",BitConverter.ToUInt64(data,72)}
   };
  });
 }
 public static Dictionary<string,object> ReadSwordNativeInit3194(int pid,long ticks){
  var selection=ReadMonsterClass3183(pid,ticks);
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialSnapshotReader3032(pid,ticks,(h,b)=>{
   var data=Read(h,b+0x1452ca80,128);
   if(!data.SequenceEqual(Read(h,b+0x1452ca80,128)))throw new InvalidOperationException("Sword native initialization changing");
   var ownerSlots=Read(h,b+0x1452cb00,24);
   var resources=Read(h,b+0x1452cb20,40);
   var ascTrace=Read(h,b+0x1452cb58,48);
   var combat=Read(h,b+0x1452cba0,24);
   var controllerRecord=Read(h,b+0x1452cbc0,128);
   var controllerFields=new[]{"status","actor","controllerBefore","controllerAfter","called",
    "specsBefore","specsAfter","finishBefore","finishAfter","asc","thread",
    "nativeTarget","abilities","effects","reserved0","reserved1"};
   var controllerResult=new Dictionary<string,ulong>();
   for(int index=0;index<controllerFields.Length;index++)controllerResult[controllerFields[index]]=BitConverter.ToUInt64(controllerRecord,index*8);
   var behaviorRecord=Read(h,b+0x1452cc40,128);
   var behaviorFields=new[]{"status","actor","resource","tree","asc","called","thread","specsBefore","specsAfter","finishBefore","finishAfter","dispatchedBefore","dispatchedAfter","pendingBefore","pendingAfter","reserved"};
   if(!behaviorRecord.SequenceEqual(Read(h,b+0x1452cc40,128)))throw new InvalidOperationException("Sword behavior completion changing");
   var behaviorResult=new Dictionary<string,ulong>();
   for(int index=0;index<behaviorFields.Length;index++)behaviorResult[behaviorFields[index]]=BitConverter.ToUInt64(behaviorRecord,index*8);
   var roundRecord=Read(h,b+0x1452ccc0,64);
   var roundFields=new[]{"mode","level","modeIndex","modeSerial","generation","round","resetCount","reserved"};
   if(!roundRecord.SequenceEqual(Read(h,b+0x1452ccc0,64)))throw new InvalidOperationException("Sword round changing");
   var roundResult=new Dictionary<string,ulong>();
   for(int index=0;index<roundFields.Length;index++)roundResult[roundFields[index]]=BitConverter.ToUInt64(roundRecord,index*8);
   var phaseRecord=Read(h,b+0x1452cd00,208);
   var phaseFields=new[]{"status","actor","world","gameState","controller","asc","called","thread","state","applied","beginPlayFlags","pendingBefore","specsBefore","finishBefore","dispatchedBefore","specsAfter","finishAfter","dispatchedAfter","pendingAfter","round","mode","modeWorld","originalReturn","reserved","targetQuery0","targetQuery1"};
   if(!phaseRecord.SequenceEqual(Read(h,b+0x1452cd00,208)))throw new InvalidOperationException("Sword applied-phase catchup changing");
   var phaseResult=new Dictionary<string,ulong>();
   for(int index=0;index<phaseFields.Length;index++)phaseResult[phaseFields[index]]=BitConverter.ToUInt64(phaseRecord,index*8);
   var values=new ulong[16];for(int i=0;i<16;i++)values[i]=BitConverter.ToUInt64(data,i*8);
   return new Dictionary<string,object>{
    {"selection",selection},{"completed",values[0]},{"allSwordInitialization",ReadAllSword3350(pid,ticks)},
    {"controllerRepair",controllerResult},{"behaviorReady",behaviorResult},{"round",roundResult},{"phaseCatchup",phaseResult},{"phasePublisherCalls",phaseResult["reserved"]},
    {"combatInitNow",ReadSwordCombatNow(h,b,values[1],values[2])},
    {"ownerInterfaceSlots",new[]{0,8,16}.Select(i=>{var address=BitConverter.ToUInt64(ownerSlots,i);return address>=b?"0x"+(address-b).ToString("x"):null;}).ToArray()},
    {"combatInitAtReturn",BitConverter.ToUInt64(combat,0)==1?new Dictionary<string,ulong>{{"specCount",BitConverter.ToUInt64(combat,8)},{"finishRaw",BitConverter.ToUInt64(combat,16)}}:null},
    {"ascHandoff",new[]{0,8,16,24,32,40}.Select(i=>BitConverter.ToUInt64(ascTrace,i)).ToArray()},
    {"resourcesRaw",new[]{0,8,16,24,32}.Select(i=>"0x"+BitConverter.ToUInt64(resources,i).ToString("x")).ToArray()},
    {"actor","0x"+values[1].ToString("x")},{"class","0x"+values[2].ToString("x")},
    {"input",new[]{values[3],values[4]}},{"beforeC80",new[]{values[5],values[6]}},
    {"afterC80",new[]{values[7],values[8]}},{"afterC90",new[]{values[9],values[10]}},
    {"roleBefore",values[11]},{"roleAfter",values[12]},
    {"gateEB2Before",values[13]},{"gateEB2After",values[14]},
    {"thread",values[15]},{"memoryWrittenByReader",false},{"gameFunctionsInvokedByReader",false}
   };
  });
 }
 static Dictionary<string,ulong> ReadSwordContext3372(IntPtr h,ulong b){
  var raw=Read(h,b+0x1453f000,128);
  var names=new[]{"calls","status","server","context","world","gameState","gameInfo","dungeonTag","thread","sourceKind"};
  var result=new Dictionary<string,ulong>();for(int i=0;i<names.Length;i++)result[names[i]]=BitConverter.ToUInt64(raw,i*8);
  if(!raw.SequenceEqual(Read(h,b+0x1453f000,128)))throw new InvalidOperationException("Sword context receipt changing");return result;
 }
 public static Dictionary<string,object> ReadAllSword3350(int pid,long ticks){
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialMonsterTableReader3689(pid,ticks,(h,b,expanded)=>{
   ulong table=b+(expanded?0x14580000UL:0x14540000UL);int capacity=expanded?512:256;
   var header=Read(h,table,128);
   ulong world=BitConverter.ToUInt64(header,0),mode=BitConverter.ToUInt64(header,8),modeKey=BitConverter.ToUInt64(header,16),count=BitConverter.ToUInt64(header,32);
   if(count>(ulong)capacity)throw new InvalidOperationException("All sword table bounds");
   var actors=new List<Dictionary<string,object>>();
   var raw=Read(h,table+0x80,checked((int)count*512));
   for(int i=0;i<(int)count;i++){
    int at=i*512;ulong actor=BitConverter.ToUInt64(raw,at+8),key=BitConverter.ToUInt64(raw,at+464);
    if(BitConverter.ToUInt64(raw,at+472)!=world||BitConverter.ToUInt64(raw,at+480)!=mode||BitConverter.ToUInt64(raw,at+488)!=modeKey)throw new InvalidOperationException("All sword World mismatch");
    actors.Add(new Dictionary<string,object>{{"actor",actor},{"class",BitConverter.ToUInt64(raw,at+16)},{"index",(uint)key},{"serial",(uint)(key>>32)},
     {"nativeInitCompleted",BitConverter.ToUInt64(raw,at)},{"behaviorStatus",BitConverter.ToUInt64(raw,at+128)},
     {"behaviorCalled",BitConverter.ToUInt64(raw,at+168)},{"phaseStatus",BitConverter.ToUInt64(raw,at+256)},
     {"phaseCalled",BitConverter.ToUInt64(raw,at+304)},{"phaseDispatchedAfter",BitConverter.ToUInt64(raw,at+392)}});
   }
   if(!header.SequenceEqual(Read(h,table,128))||!raw.SequenceEqual(Read(h,table+0x80,raw.Length)))throw new InvalidOperationException("All sword records changing");
   return new Dictionary<string,object>{{"world",world},{"mode",mode},{"round",BitConverter.ToUInt64(header,24)},{"count",count},{"capacity",capacity},
    {"contextDataSource",ReadSwordContext3372(h,b)},{"overflow",BitConverter.ToUInt64(header,40)},{"phaseEvents",BitConverter.ToUInt64(header,48)},{"invalidated",BitConverter.ToUInt64(header,56)},{"actors",actors},{"memoryWritten",false}};
  });
 }
 public static Dictionary<string,object> ReadObservedSword3300(int pid,long ticks,ulong actor,ulong observedClass){
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialSnapshotReader3032(pid,ticks,(h,b)=>{
   var result=ReadSwordCombatNow(h,b,actor,observedClass);
   if((string)result["status"]=="same_selected_sword")result["status"]="same_world_observed_visual_sword";
   return result;
  });
 }
 static Dictionary<string,object> ReadSwordCombatNow(IntPtr handle,ulong image,ulong actor,ulong expectedClass){
  try{
   if(actor<0x10000 || expectedClass<0x10000)return new Dictionary<string,object>{{"status","not_selected"}};
   var objectRoot=Read(handle,image+0xe230000,12);
   ulong table=BitConverter.ToUInt64(objectRoot,0);
   int objectCount=BitConverter.ToInt32(objectRoot,8);
   if(table<0x10000 || objectCount<1 || objectCount>2000000)throw new InvalidOperationException("Object table bounds");
   Func<ulong,byte[]> identity=address=>{
    var header=Read(handle,address,40);
    int index=BitConverter.ToInt32(header,12);
    if(index<0 || index>=objectCount)throw new InvalidOperationException("Object index bounds");
    ulong chunk=BitConverter.ToUInt64(Read(handle,table+8UL*(ulong)(index>>16),8),0);
    var item=Read(handle,chunk+24UL*(ulong)(index&65535),24);
    if(BitConverter.ToUInt64(item,8)!=address || (BitConverter.ToUInt32(item,4)&0x10200000)!=0)
     throw new InvalidOperationException("Object identity changed");
    return item;
   };
   var actorIdentity=identity(actor);
   ulong world=BitConverter.ToUInt64(Read(handle,image+0x1452d038,8),0);
   identity(world);
   var levels=Read(handle,world+0x1c8,16);
   int levelCount=BitConverter.ToInt32(levels,8);
   if(levelCount<1||levelCount>256)throw new InvalidOperationException("Current World level bounds");
   var levelEntries=Read(handle,BitConverter.ToUInt64(levels,0),levelCount*8);
   ulong actorLevel=BitConverter.ToUInt64(Read(handle,actor+0x20,8),0);
   bool sameWorld=false;for(int i=0;i<levelCount;i++)sameWorld|=BitConverter.ToUInt64(levelEntries,i*8)==actorLevel;
   if(!sameWorld)throw new InvalidOperationException("Selected sword does not belong to current entry World");
   if(BitConverter.ToUInt64(Read(handle,actor+0x10,8),0)!=expectedClass)throw new InvalidOperationException("Selected sword class changed");
   ulong asc=BitConverter.ToUInt64(Read(handle,actor+0x780,8),0);
   var ascIdentity=identity(asc);
   if(BitConverter.ToUInt64(Read(handle,asc+0xa8,8),0)!=actor)throw new InvalidOperationException("Sword ASC owner mismatch");
   var headerNow=Read(handle,asc+0x520,16);
   int count=BitConverter.ToInt32(headerNow,8),capacity=BitConverter.ToInt32(headerNow,12);
   if(count<0 || count>256 || capacity<count || capacity>4096 ||
      (count>0 && BitConverter.ToUInt64(headerNow,0)<0x10000))throw new InvalidOperationException("Spec array bounds");
   byte finish=Read(handle,asc+0x12c8,1)[0];
   if(!headerNow.SequenceEqual(Read(handle,asc+0x520,16)) ||
      !levels.SequenceEqual(Read(handle,world+0x1c8,16)) ||
      !levelEntries.SequenceEqual(Read(handle,BitConverter.ToUInt64(levels,0),levelCount*8)) ||
      BitConverter.ToUInt64(Read(handle,actor+0x20,8),0)!=actorLevel ||
      !actorIdentity.SequenceEqual(identity(actor)) || !ascIdentity.SequenceEqual(identity(asc)) ||
      BitConverter.ToUInt64(Read(handle,actor+0x780,8),0)!=asc ||
      BitConverter.ToUInt64(Read(handle,asc+0xa8,8),0)!=actor)
    throw new InvalidOperationException("Sword state changed during observation");
   return new Dictionary<string,object>{{"status","same_selected_sword"},{"specCount",count},
    {"finishRaw",finish},{"asc","0x"+asc.ToString("x")},{"world","0x"+world.ToString("x")},
    {"health",ReadSwordHealth3300(handle,image,asc,identity)},{"capturedUtc",DateTime.UtcNow.ToString("o")}};
  }catch(Exception error){return new Dictionary<string,object>{{"status","unknown"},{"reason",error.Message}};}
 }
 // Read only the selected sword's native first matching attribute set. Serial0
 // is allowed for ordinary live objects, as in SnapshotLive3031/3041; no write
 // qualification or global typed-object reader policy is changed here.
 static Dictionary<string,object> ReadSwordHealth3300(IntPtr handle,ulong image,ulong asc,Func<ulong,byte[]> identity){
  try{
   var array=Read(handle,asc+0x1080,16);int count=BitConverter.ToInt32(array,8),cap=BitConverter.ToInt32(array,12);
   if(count<0||count>128||cap<count||cap>1024)throw new InvalidOperationException("Attribute array bounds");
   var entries=Read(handle,BitConverter.ToUInt64(array,0),count*8);
   ulong canonical=BitConverter.ToUInt64(Read(handle,image+0xe41f468,8),0);var canonicalIdentity=identity(canonical);
   var expected=Read(handle,canonical,0x40);int depth=BitConverter.ToInt32(expected,0x38);
   if(depth<0||depth>128)throw new InvalidOperationException("Attribute canonical class bounds");
   for(int i=0;i<count;i++){
    ulong attribute=BitConverter.ToUInt64(entries,i*8);if(attribute==0)continue;
    var before=identity(attribute);var body=Read(handle,attribute,0x850);
    ulong cls=BitConverter.ToUInt64(body,0x10);identity(cls);var actual=Read(handle,cls,0x40);
    int actualDepth=BitConverter.ToInt32(actual,0x38);if(actualDepth<0||actualDepth>128)throw new InvalidOperationException("Attribute class bounds");
    if(actualDepth<depth)continue;
    ulong chain=BitConverter.ToUInt64(actual,0x30);
    if(BitConverter.ToUInt64(Read(handle,chain+8UL*(ulong)depth,8),0)!=canonical+0x30)continue;
    float health=BitConverter.ToSingle(body,0x82c),maximum=BitConverter.ToSingle(body,0x84c);
    if(!float.IsFinite(health)||!float.IsFinite(maximum))throw new InvalidOperationException("Non-finite native health");
    if(!before.SequenceEqual(identity(attribute))||!canonicalIdentity.SequenceEqual(identity(canonical))||
       !array.SequenceEqual(Read(handle,asc+0x1080,16))||!entries.SequenceEqual(Read(handle,BitConverter.ToUInt64(array,0),count*8))||
       !body.Skip(0x820).Take(0x30).SequenceEqual(Read(handle,attribute+0x820,0x30)))
     throw new InvalidOperationException("Health changed during observation");
    return new Dictionary<string,object>{{"status","native_first_matching_attribute_set"},{"attribute","0x"+attribute.ToString("x")},
     {"index",i},{"current",health},{"maximum",maximum},{"serialAssigned",BitConverter.ToInt32(before,16)!=0},{"atomicSnapshot",false}};
   }
   return new Dictionary<string,object>{{"status","no_matching_attribute_set"}};
  }catch(Exception error){return new Dictionary<string,object>{{"status","unknown"},{"reason",error.Message}};}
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
 public static Dictionary<string,object> ReadUserItems3101(int pid,long ticks,ulong nonce){
  return (Dictionary<string,object>)SelectedRoleRecord748.WithTutorialSnapshotReader3032(pid,ticks,(h,b)=>{
   byte[] init=Read(h,b+0x1452c300,400);
   if(BitConverter.ToUInt64(init,0)!=0x3434303354494e49UL||BitConverter.ToUInt64(init,8)!=nonce)throw new InvalidOperationException("User inventory observation run mismatch");
   ulong user=BitConverter.ToUInt64(init,328);if(user<0x10000)throw new InvalidOperationException("Native user not recorded");
   byte[] header=Read(h,user+0x260,16);ulong data=BitConverter.ToUInt64(header,0);int count=BitConverter.ToInt32(header,8),cap=BitConverter.ToInt32(header,12);
   if(count<0||count>64||cap<count||cap>4096||(count>0&&data<0x10000))throw new InvalidOperationException("Native user items array bounds");
   var rows=new List<object>();
   for(int i=0;i<count;i++){
    byte[] row=Read(h,data+(ulong)i*0x188,0x28);ulong text=BitConverter.ToUInt64(row,8);int n=BitConverter.ToInt32(row,16),capacity=BitConverter.ToInt32(row,20);
    if(n<1||n>257||capacity<n||capacity>4096||text<0x10000)throw new InvalidOperationException("Native user item resource text bounds");
    byte[] value=Read(h,text,n*2);if(value[value.Length-1]!=0||value[value.Length-2]!=0)throw new InvalidOperationException("Native user item resource text incomplete");
    rows.Add(new Dictionary<string,object>{{"id",BitConverter.ToUInt64(row,0).ToString(CultureInfo.InvariantCulture)},{"itemId",System.Text.Encoding.Unicode.GetString(value,0,value.Length-2)},{"inventoryId",BitConverter.ToUInt32(row,24)},{"slotId",BitConverter.ToUInt32(row,28)},{"itemCount",BitConverter.ToUInt32(row,32)}});
   }
   if(!header.SequenceEqual(Read(h,user+0x260,16)))throw new InvalidOperationException("Native user inventory changed during observation");
   //3102 proves User4C0 maps original temporary IDs to native generated IDs,
   //24-byte nodes: key0/value8, sparse maxIndex8/freeCount34. Read only a
   //hole-free, stable map; do not guess allocation bits or invoke a game API.
   byte[] map=Read(h,user+0x4c0,80);ulong mapData=BitConverter.ToUInt64(map,0);int mapCount=BitConverter.ToInt32(map,8),mapCapacity=BitConverter.ToInt32(map,12),free=BitConverter.ToInt32(map,52);
   var mappings=new List<object>();bool mapReadable=mapCount>=0&&mapCount<=128&&mapCapacity>=mapCount&&mapCapacity<=4096&&free==0&&(mapCount==0||mapData>=0x10000);
   if(mapReadable)for(int i=0;i<mapCount;i++){byte[] pair=Read(h,mapData+(ulong)i*24,16);mappings.Add(new Dictionary<string,object>{{"temporaryId",BitConverter.ToUInt64(pair,0).ToString(CultureInfo.InvariantCulture)},{"registeredId",BitConverter.ToUInt64(pair,8).ToString(CultureInfo.InvariantCulture)}});}
   if(!map.SequenceEqual(Read(h,user+0x4c0,80)))throw new InvalidOperationException("Native ID registration map changed during observation");
   return new Dictionary<string,object>{{"user","0x"+user.ToString("x")},{"callbackCode",BitConverter.ToUInt64(init,312)},{"count",count},{"capacity",cap},{"items",rows},{"uidMapLeading64",Convert.ToHexString(Read(h,user+0x408,64))},{"temporaryMapReadable",mapReadable},{"temporaryMapCount",mapCount},{"temporaryMapFree",free},{"temporaryMapHeader",Convert.ToHexString(map)},{"temporaryMappings",mappings}};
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

