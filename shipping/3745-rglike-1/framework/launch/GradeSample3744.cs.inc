 // Read only the fixed counters that the local 3744 gameplay state publishes.
 // Never assign a partially reset snapshot to another match.
 public static object DecodeGradeSample3744(byte[] key,byte[] block,byte[] after){
  return DecodeGradeSample3744(key,block,after,null);
 }
 public static object DecodeGradeSample3744(byte[] key,byte[] block,byte[] after,byte[] infernoBlock){
  return DecodeGradeSample3744(key,block,after,infernoBlock,null);
 }
 public static object DecodeGradeSample3744(byte[] key,byte[] block,byte[] after,byte[] infernoBlock,byte[] hoard){
  if(key.Length!=32||block.Length!=1560||!key.SequenceEqual(after)||
     BitConverter.ToUInt64(key,0)==0||BitConverter.ToUInt64(key,8)==0||
     BitConverter.ToUInt32(block,0)!=1)return null;
  var sample=new System.Collections.Generic.Dictionary<string,object>{
   {"matchKey",Convert.ToHexString(key,16,16).ToLowerInvariant()},
   {"generation",BitConverter.ToUInt64(key,8)},
   {"catalog",BitConverter.ToUInt32(block,4).ToString("x8")},
   {"observations",Convert.ToBase64String(block,8,1552)}
  };
  if(infernoBlock!=null&&infernoBlock.Length==784&&
     BitConverter.ToUInt32(infernoBlock,776)==1&&BitConverter.ToUInt32(infernoBlock,780)==1)
   sample["infernoObservations"]=Convert.ToBase64String(infernoBlock,0,776);
  if(hoard!=null&&hoard.Length==16)sample["hoard3745"]=Convert.ToBase64String(hoard);
  return sample;
 }
 static object GradeSample3744(IntPtr h,IntPtr image){
  const int layout=0x14571000;
  var key=Read(h,image,layout,32);
  var block=Read(h,image,layout+29248,1560);
  var inferno=Read(h,image,layout+31936,784);
  var hoard=Read(h,image,layout+32752,16);
  // Keep the original 40 groups in their own archive field. The six
  // additional chest groups share the same match and generation guard.
  const int shrineBytes=40*4, chestBytes=6*4;
  var groups=Read(h,image,0x14562400+0x698,4+shrineBytes+chestBytes);
  var sample=DecodeGradeSample3744(key,block,Read(h,image,layout,32),inferno,hoard);
  if(sample is System.Collections.Generic.Dictionary<string,object> counters &&
     BitConverter.ToUInt32(groups,0)==0x36524853) {
   counters["shrineGroups3745"]=Convert.ToBase64String(groups,4,shrineBytes);
   counters["chestGroups3745"]=Convert.ToBase64String(groups,4+shrineBytes,chestBytes);
  }
  return sample;
 }
