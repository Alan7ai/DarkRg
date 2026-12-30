using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

// One fixed host data record only. No remote threads, protection changes,
// allocation, executable writes or game API invocation.
public static class SelectedRoleRecord748 {
 // Read only the fixed counters that the local 3744 gameplay state publishes.
 // Never assign a partially reset snapshot to another match.
 public static object DecodeGradeSample3744(byte[] key,byte[] block,byte[] after){
  return DecodeGradeSample3744(key,block,after,null);
 }
 public static object DecodeGradeSample3744(byte[] key,byte[] block,byte[] after,byte[] infernoBlock){
  return DecodeGradeSample3744(key,block,after,infernoBlock,null);
 }
 public static object DecodeGradeSample3744(byte[] key,byte[] block,byte[] after,byte[] infernoBlock,byte[] hoard){
  return DecodeGradeSample3744(key,block,after,infernoBlock,hoard,null);
 }
 public static object DecodeGradeSample3744(byte[] key,byte[] block,byte[] after,byte[] infernoBlock,byte[] hoard,byte[] difficulty){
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
  // Shared storage. Only keep these fields for an owned Roguelike round.
  if(difficulty!=null&&difficulty.Length==16){
   sample["rglTier3745"]=(int)difficulty[15];
   if(difficulty[15]==3)sample["nightmare3745"]=Convert.ToBase64String(difficulty,0,8);
  }
  return sample;
 }
 static object GradeSample3744(IntPtr h,IntPtr image){
  const int layout=0x14571000;
  var key=Read(h,image,layout,32);
  var block=Read(h,image,layout+29248,1560);
  var inferno=Read(h,image,layout+31936,784);
  var difficulty=Read(h,image,layout+32736,16);
  var hoard=Read(h,image,layout+32752,16);
  // Keep the original 40 groups in their own archive field. The six
  // additional chest groups share the same match and generation guard.
  const int shrineBytes=40*4, chestBytes=6*4;
  var groups=Read(h,image,0x14562400+0x698,4+shrineBytes+chestBytes);
  var sample=DecodeGradeSample3744(key,block,Read(h,image,layout,32),inferno,hoard,difficulty);
  if(sample is System.Collections.Generic.Dictionary<string,object> counters &&
     BitConverter.ToUInt32(groups,0)==0x36524853) {
   counters["shrineGroups3745"]=Convert.ToBase64String(groups,4,shrineBytes);
   counters["chestGroups3745"]=Convert.ToBase64String(groups,4+shrineBytes,chestBytes);
  }
  return sample;
 }

 const int RecordRva=0x10a57900, CurrentRva=0x10a57400, CodeRva=340897792, CodeBytes=24244, LookupCallRva=0x668f594;
 const string HostPath=@".\runtime\client\DungeonCrawler\Binaries\Win64\DungeonCrawler.host-diagnostic-v72.exe";
 const string CodeHash="0351acbaaf89c3df86be7795d3c78b35e87a2aae2edf5794da2132e30c93f7b6";
 public static ulong QueryEventsBeforePublication {get;private set;}
 public static bool PriorQueryAccountMatchesPublished {get;private set;}
 [DllImport("kernel32.dll",SetLastError=true)] static extern IntPtr OpenProcess(uint access,bool inherit,int pid);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool ReadProcessMemory(IntPtr h,IntPtr a,byte[] b,UIntPtr n,out UIntPtr read);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool WriteProcessMemory(IntPtr h,IntPtr a,byte[] b,UIntPtr n,out UIntPtr written);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool QueryFullProcessImageName(IntPtr h,uint flags,StringBuilder name,ref uint size);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool GetProcessTimes(IntPtr h,out long creation,out long exit,out long kernel,out long user);
 [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
 static string Hash(byte[] b){using(var sha=SHA256.Create())return Convert.ToHexString(sha.ComputeHash(b)).ToLowerInvariant();}
 static byte[] Read(IntPtr h,IntPtr b,int r,int n){var data=new byte[n];UIntPtr got;if(!ReadProcessMemory(h,IntPtr.Add(b,r),data,(UIntPtr)n,out got)||got.ToUInt64()!=(ulong)n)throw new IOException("Owned host read failed");return data;}
 static void Write(IntPtr h,IntPtr b,int r,byte[] data){UIntPtr got;if(!WriteProcessMemory(h,IntPtr.Add(b,r),data,(UIntPtr)data.Length,out got)||got.ToUInt64()!=(ulong)data.Length)throw new IOException("Owned role data write incomplete; stop this host before retry");}
 public static byte[] Payload(ulong nonce,uint level,string[] values){
  if(nonce==0||level<1||level>int.MaxValue||values==null||values.Length!=4)throw new ArgumentException("Role input unavailable");
  var data=new byte[608];Array.Copy(BitConverter.GetBytes(nonce),0,data,8,8);Array.Copy(BitConverter.GetBytes(level),0,data,64,4);
  for(int i=0;i<4;i++){
   string s=values[i];if(String.IsNullOrEmpty(s)||s.Length>64||s.Any(c=>c<' '||c=='\x7f'))throw new ArgumentException("Role identity unavailable");
   byte[] text=Encoding.Unicode.GetBytes(s+"\0");Array.Copy(BitConverter.GetBytes(s.Length+1),0,data,68+i*4,4);Array.Copy(text,0,data,84+i*130,text.Length);
  }
  return data;
 }
 public static string LoadoutRecordSHA256 {get;private set;}
 public static byte[] LoadoutPayload(ulong nonce,uint gender,byte[] wire,int expectedItems,int[] indices,string[] ids){
  if(nonce==0||(gender!=1&&gender!=2)||wire==null||wire.Length<1||wire.Length>32768||expectedItems<0||expectedItems>64||indices==null||ids==null||indices.Length!=6||ids.Length!=6)throw new ArgumentException("Complete selected loadout unavailable");
  var data=new byte[0x9000];Array.Copy(BitConverter.GetBytes(nonce),0,data,8,8);Array.Copy(BitConverter.GetBytes(gender),0,data,0x38,4);Array.Copy(BitConverter.GetBytes(wire.Length),0,data,0x3c,4);Array.Copy(BitConverter.GetBytes(expectedItems),0,data,0x40,4);Array.Copy(BitConverter.GetBytes(1031),0,data,0x44,4);
  for(int i=0;i<6;i++){
   if(indices[i]!=i+1)throw new ArgumentException("Exact six native slots required");int at=0x48+i*140;Array.Copy(BitConverter.GetBytes(indices[i]),0,data,at,4);string id=ids[i]??"";
   if(id.Length==0)continue;
   if(id.Length>64||id.Any(c=>c<' '||c=='\x7f')||!id.StartsWith(i<4?"DesignDataPerk:Id_Perk_":"DesignDataSkill:Id_Skill_",StringComparison.Ordinal))throw new ArgumentException("Native equipped ability ID unavailable");
   var text=Encoding.Unicode.GetBytes(id+"\0");Array.Copy(BitConverter.GetBytes(id.Length+1),0,data,at+4,4);Array.Copy(text,0,data,at+8,text.Length);
  }
  Array.Copy(wire,0,data,0x390,wire.Length);return data;
 }
 // Separate fixed client3006 binding. The existing v72 publisher is unchanged.
 const string TutorialClientPath=@".\runtime\client\DungeonCrawler\Binaries\Win64\DungeonCrawler.exe";
 const string TutorialClientHash="2c877f9579c73c859c580707aa460ce8abd8ce9f28df55dbd918f3af8cf7b3e1";
 const int TutorialCodeRva=0x15000000,TutorialCodeBytes=6448,TutorialBridgeRva=0x15001930,TutorialStateRva=0x1452c000;
 const string TutorialCodeHash="6f869d6593af4beee87b75e6d92b99bdbc4cdfae61d6fe91e2b7ab1052667cd5";
 static IntPtr TutorialHandle(int pid,long ticks,bool writable,out IntPtr image,bool snapshot=false,Action<bool> monsterTableBinding=null){
  var h=OpenProcess(writable?0x1038u:0x1010u,false,pid);if(h==IntPtr.Zero)throw new IOException("Owned tutorial handle unavailable");
  try{
   long created,exit,kernel,user;if(!GetProcessTimes(h,out created,out exit,out kernel,out user)||DateTime.FromFileTimeUtc(created).Ticks!=ticks)throw new IOException("Tutorial process start mismatch");
   var name=new StringBuilder(32768);uint size=32768;
   if(!QueryFullProcessImageName(h,0,name,ref size)||!String.Equals(Path.GetFullPath(name.ToString()),TutorialClientPath,StringComparison.OrdinalIgnoreCase))throw new IOException("Tutorial process path mismatch");
   string expectedFile=snapshot?"9aa28ed4c4c292bb6f74e64aae3f0e1f65ba57097c56e488d1c26f8bf1577586":TutorialClientHash;
   string actualFile;
   using(var stream=File.OpenRead(TutorialClientPath))using(var sha=SHA256.Create())actualFile=Convert.ToHexString(sha.ComputeHash(stream)).ToLowerInvariant();
   bool repeat=snapshot&&actualFile=="d99dae39c37356efab992eebdf37f2a03fdde81ff1ad17a2414cb857a754fe41";
   bool dynamicRole=snapshot&&actualFile=="b7c161cb93ed079b6e3e6919d9576e38173202f063c1b08de105fc7e1d15690c";
   bool nativeMonsters=snapshot&&actualFile=="aa64b18925fe73e78bfd24d9c935554cfe77ecb7069c0587b2f593a8eb58dff1";
   bool seamObservation=snapshot&&actualFile=="cd837a45d324d8345800fdcbf188d8398824398c6659db426a3f7647dd192822";
   bool seamWallRefresh=snapshot&&actualFile=="935d7fbebeb41e8290d24d9d206dba8bdf207d84c76eb4f1ac9d63bc0eab133d";
   bool seamWallLiveFix=snapshot&&actualFile=="b738fb63bf8d0d8a49be0ea0632026b130282e14ae1df85b4ef589c73807d1ad";
   bool seamNativeBuild=snapshot&&actualFile=="9d6e081f32f53e9c3dbfad9c2de0b1a76ddd496c3f911edd17482465af629447";
   bool seamRegistryFix=snapshot&&actualFile=="620ed6d822f42a19361641413028a2976b0db915f4586ff242ecfb06104ca4aa";
   bool seamGeometry=snapshot&&actualFile=="f68eebe90c31711790c4e458c4cd3c1382671b8e09de4cdcb20a36e84b00555e";
   bool seamGround=snapshot&&actualFile=="de6384603a14b51656c64b5736dbb93fd72b3abef1736fa1485e91e7faa8d325";
   bool seamDoorTransition=snapshot&&actualFile=="198db6676f8d4c8fc02a21f48c866f826a4e4d867621a3b86b4d233eb7b684f8";
   bool nativeBluePedestal=snapshot&&(actualFile=="a0f56e879ab2f782fe764fa8994e202cb6e9c9b52bc27aca1d6b53933a8a4f04"||actualFile=="f7aed2bb94c7d4969759a79b91dbd97e5a791487ef28bb6656c07301acff5f8f");
   bool ruins3x3=snapshot&&actualFile=="19a9b4c5b00d2b720becee3f887dd27c35b703b064f7cd49a60d4e56118e6872";
   bool ruins2x2=snapshot&&actualFile=="69cdf82c69292fbe6bc67ff3344e09194f13043cbb18c325c17f0d029018fe70";
   bool ruinsNearbyTrace=snapshot&&actualFile=="1faeeb55d89760ed5505ce923f17710540a5bf381e7baaf259d3937a90f5c94e";
   bool ruinsNearby=ruinsNearbyTrace||snapshot&&actualFile=="3ce6c03707f90beebbc7a10d79c5930855a72661fd3766f7ecc7860d5e602a09";
   bool highRollerLoot=snapshot&&actualFile=="f881d4174eb85cd5e5651f92e051ffba435b6fb6b1de4b68aad43877864c87a4";
   bool highRollerEntry=highRollerLoot||snapshot&&actualFile=="04c2426f1d3d3cde5e4e637f034b26fc7894ad6db07ea7491010c22f1e5a5ed3";
   bool craftStonesPopup=highRollerEntry||snapshot&&actualFile=="56aa2825ab012b959aa94d58f3065ff60d84e63289ec754be55bf5e1ef756bf3";
   bool craftStones=craftStonesPopup||snapshot&&actualFile=="dcaf764acfdade0ca470dea6825ec567f5b5616f022822a288cd6c026ff723fa";
   bool affixRework=craftStones||snapshot&&actualFile=="28d34cbd3d6a84a6025a70543197f1a8873af6f3931baa659e0ae7cc0c7d9d35";
   bool mapStashJeweler=affixRework||snapshot&&actualFile=="19ac0086f134c7b03164851a504e2e27887e1ba5e72160cb06124d46e5d62c40";
   bool ruinsCullRefresh=mapStashJeweler||ruinsNearby||ruins2x2||snapshot&&actualFile=="754328d123b1edd7829f75e54ad0a1854e8b04f87725263fdbc1c723c14f47fe";
   bool ruinsNav512=ruinsCullRefresh||snapshot&&actualFile=="e98dcc6982ab5a28b985f62eacad9b11fac09cbf39d2572cf4cb84805fde573b";
   bool ruinsMonster512=ruinsNav512||snapshot&&actualFile=="bb324761862a379b790144c4eba47f2f1320ef63ef2e7e96872e9c294ad5e33f";
   bool ruins5x5=ruinsMonster512||snapshot&&actualFile=="00c5c2ae16b98a143822636f513431358cb5ebc29e8e950b0260874491281236";
   bool highRollerMonsters=ruins5x5||ruins3x3||snapshot&&actualFile=="b29c061e88294bd764b1894f7bd475f90bfa55179bce23ccda7d507a757644be";
   bool ruinsSky=highRollerMonsters||snapshot&&actualFile=="65a08eaadad8fec4c3cc28a97a32bb0a8c86effeb1d854e3432d9abb57c6bc53";
   bool fixedLayout=ruinsSky||nativeBluePedestal||seamDoorTransition||seamGround||seamGeometry||seamRegistryFix||seamNativeBuild||seamWallLiveFix||seamWallRefresh||seamObservation||snapshot&&(actualFile=="b17fb990bfa8bd194ffcb5a8999a95db0d5b540106d21a85f8168eabc6b3e588"||actualFile=="213df9b94fc5094175f2e1661711912b89ac813f20c514f524e0713be4dcace1");
   bool fixedFault=fixedLayout||snapshot&&actualFile=="8e9283ed2baa95a1b58086bf8dde448c2c9c5122a5c199e1cdb54fa29557dff2";
   bool hitCatalog=fixedFault||snapshot&&(actualFile=="a19172268ec18eae55ccc15814ce526aac8d1048d9fd6abdb2a86d12244f0294"||actualFile=="2bcc71c820214115352405a0c7cebf2ad54bdf44955a99a4b1246da543164bfc"||actualFile=="e5d102383a3b4cdf139a179eec2043c2e74b959f1d897da5e5b23370dc1b63bf");
   bool hitRetry=snapshot&&actualFile=="92db44285b576506fa59aff7481f0ff6be2518007b6141a501ced34f25e21846";
   bool hitAsync=snapshot&&actualFile=="81e79fa81edc7a71cf7e81e9947c295373daeb0013d322cb6cff4f817a749a13";
   bool hitRepairExpanded=snapshot&&actualFile=="53c922df5a8bca03a87f3987d26aa7b94ae6eec2d207b4ef122fbd2981b55867";
   bool hitRepair=snapshot&&actualFile=="2497a5dcfb548d6203dd46b6760c175188bf91663d90ee25a2f8417c7f71b19f";
   bool hitDetail=snapshot&&actualFile=="14bb1ea4e5d734c46dfcfd65ac8a76047c6f411db3d00bd6f2849cb863a86e5f";
   bool hitStages=snapshot&&actualFile=="85401d6cbf29db618a3da2a18729597abb8a2a61292cc2d816e0d685f66850d1";
   bool bothHitBlood=snapshot&&actualFile=="a04f73217c7db207c6720370a7d323b546fc6971704435aeb3e205d44fedc0fc";
   bool hitBloodTrace=snapshot&&actualFile=="0baa616a31a7173fd18dbc9c3f3a9eece6048b6b054c60ccb773fe8c40b7a4d8";
   bool soundTrace=snapshot&&actualFile=="ebc66daaa1df06e3a6734011155cd3fa45b73810013a42b7dee4dc9d7cc655f5";
   bool gradeDirect=snapshot&&actualFile=="bf9efcc357a73e40353718396da962b15c8f4fe9296021009a50d4ec3251149e";
   bool gradePath=snapshot&&actualFile=="2623c45c884f3eef6e439394cda8df244dc88d18e6bb3b55184855eb810c3edd";
   bool gradeCatalog=snapshot&&actualFile=="fa6fc10c331c118e2d49b08f11d1e635f67611c94a5ec740aaaba4b0f02d8618";
   bool mummyVariants=snapshot&&actualFile=="7a80de812ea981a10903af46c1bc931e3b703d4159e0eaef5682b2a2a8cc4a28";
   bool bathAsync=snapshot&&actualFile=="a631f01a0f72bf27da1df391648b5e3777b77c283de73cee834f2b85a79cdbc2";
   bool bathMonsters=snapshot&&actualFile=="70a9c1842f9e60956a6fb05ca822716f0e45d7d269429dc548690ad463cf8e24";
   bool mummyAsync=snapshot&&(actualFile=="170d40bb63460943a1645492d847f355b4e72ffc8f4322cedf438d09d0f5aa53"||actualFile=="ab0bbf809dd1deb756231c90a8194c84366692ddf29a8007430f0b970875b1c3");
   bool expandedMonsters=snapshot&&actualFile=="40c91bcbf1fec67807885f2009f9edcd103cf721f1d283dfcaf7f2788cd39ebd";
   bool mimicPoint=snapshot&&actualFile=="1e49f732617d46d804d9bd7bcf3ff4d866820842c7628e75f54d7d941c6c04e4";
   bool livingArmor=snapshot&&actualFile=="7205ee545ce6f73c71d1c7b39af0c89cb0cbf74884e2d7e955527691698b6082";
   bool guardman=snapshot&&actualFile=="ce51be2710a3ea6af5b89c45805b7277618404533bbc46f18770cc385e573703";
   bool swordContext=snapshot&&actualFile=="bd74129d17bcdd664ad2a3fd4ddb6b083593e94460884abe78e6857541507c86";
   bool allSwords=snapshot&&actualFile=="1cc9bbc40ec8efa9f51827f289ef49fb8033af968ee1af4a2796928098e2cb49";
   bool swordAppliedPhase=snapshot&&actualFile=="598e64985a71ff937c68037cdccc0b6697dcb50b6556ef8a5627fb09488d8b0c";
   bool swordPhaseReady=snapshot&&actualFile=="26a6e995c26ec166a58cc259feb99366e7693ca6f5d82dce674297b3b64a3710";
   bool swordRoundReady=snapshot&&actualFile=="2a492c02b3f5867d7b4586d3473ca4ded7582012da170cd1742ff24416bfffb8";
   bool swordBehaviorReady=snapshot&&actualFile=="653d02a973d71f983f4736bee9057aecdb96f165527dcedd3823dddeacf092e4";
   bool swordControllerRepair=snapshot&&actualFile=="7d4617f69b5232ea222c7eb11c93ad3be61c1856e79bf8bfc0d9aece88763115";
   bool swordCombatTrace=snapshot&&actualFile=="b28bd87e0b4de03587c3510b7dc7fc2d1d4a2984688302a37679eb04642ab98c";
   bool swordAscTrace=snapshot&&actualFile=="23fa9b37f53b381c9518a873996d02207f2da6c84b7fa94d3b94af236ae49a99";
   bool swordResourceTrace=snapshot&&actualFile=="9445da17ae0e3aad1957a83e9c8aa69504efb613672f86b7190dbdb5254f8efc";
   bool swordOwnerTrace=snapshot&&actualFile=="7d3a6ab9c32bb36609f200907493dce69b7249b98ea4af9101fb7e5dba14600b";
   bool singleSword=snapshot&&actualFile=="eb013161c83ea9a86be5983ee1f93fe22b1c68ef4e6ee96ed614d39b0397d0aa";
   bool nativeMonsterInit=snapshot&&actualFile=="a87ed3d5020a7f03a73c815062590cdd41e3e72bb6642529e7366bcc7f885af4";
   if(!hitCatalog&&!hitRetry&&!hitAsync&&!hitRepairExpanded&&!hitRepair&&!hitDetail&&!hitStages&&!bothHitBlood&&!hitBloodTrace&&!soundTrace&&!gradeDirect&&!gradePath&&!gradeCatalog&&!mummyVariants&&!bathAsync&&!bathMonsters&&!mummyAsync&&!expandedMonsters&&!mimicPoint&&!livingArmor&&!guardman&&!swordContext&&!allSwords&&!swordAppliedPhase&&!swordPhaseReady&&!swordRoundReady&&!swordBehaviorReady&&!swordControllerRepair&&!swordCombatTrace&&!swordAscTrace&&!swordResourceTrace&&!swordOwnerTrace&&!singleSword&&!nativeMonsterInit&&!nativeMonsters&&!dynamicRole&&!repeat&&actualFile!=expectedFile)throw new IOException("Exact reviewed tutorial client file required");
   using(var process=Process.GetProcessById(pid))image=process.MainModule.BaseAddress;
   if(Hash(Read(h,image,TutorialCodeRva,fixedFault?44400:hitCatalog?41900:hitRetry?41900:hitAsync?41628:hitRepairExpanded?41212:hitRepair?40940:hitDetail?40380:hitStages?40092:bothHitBlood?39756:hitBloodTrace?39537:soundTrace?39554:gradeDirect?38982:gradePath?38902:gradeCatalog?38886:mummyVariants?38214:bathAsync?37350:bathMonsters?37366:mummyAsync?35830:expandedMonsters?34134:mimicPoint?32998:livingArmor?32998:guardman?32998:swordContext?32982:allSwords?32278:swordAppliedPhase?32041:swordPhaseReady?30649:swordRoundReady?28665:swordBehaviorReady?27305:swordControllerRepair?25977:swordCombatTrace?25257:swordAscTrace?25049:swordResourceTrace?24889:swordOwnerTrace?24825:singleSword?24745:nativeMonsterInit?24569:nativeMonsters?24553:dynamicRole?23817:repeat?23961:snapshot?23369:TutorialCodeBytes))!=(highRollerLoot?"14a2d5ecc346eaf6e81468078ff1a56ca2a2736a64f26269325a60a172a3473e":ruinsMonster512?"69a5087f144b7935ec42b912ccf276565412624d6409a3e8d8fe3aa41a87ec47":fixedFault?"e4c7b62c55e8932e2bf57c3f58ef269cfc78121d58c678fdd8373e0b00fc06b2":hitCatalog?"2acb3bbf05f0cafcc54dc7574b18676b19bd43a7ff2fd0559319a7d2c1bd910b":hitRetry?"35924a191f576ace3c079db1691845533e5581e8a3190678cefee55aaa3a3344":hitAsync?"a3932d351cf7ad8c21f018db2899c70587b7fee905a0e235b6303963be6a95cf":hitRepairExpanded?"d6d5d0e2c58dca9084979ff332cb51adb5c0e1b65afdbc12fe88d84a6a884d23":hitRepair?"119c1149eeeb61e0d776ad972ee6d1848d4753bd7f5ca332a47d30692361e4dc":hitDetail?"64cb214e168a1578e950556dfa9de8d1b1f6a4415b5ea650e518e8fe7fbcb6ef":hitStages?"666352c190a125b53c7ff29bcd0573ed2c2fcf221b502e921bf8c47af29ccad9":bothHitBlood?"ae386af79bcb477444578fb2a8ee2da338f876147349e72ecb1e10ea36902c11":hitBloodTrace?"bb4741f0eb2dd21e3995bdc1428d68e19cdaa7b9baf0c49a7b705f5a9807bd0b":soundTrace?"174d9846e5b6a92f2bb4d45baebd2d4e67f37a18f802a76a5ac551c68550fbc9":gradeDirect?"7ec8166358a1c09bf042a71556449b16c9e0d8e49d900de49ed17ad4817f6a1c":gradePath?"704e60f397c61e2ab9665ff030fb3b0c95f85bb0eac7ec878789f6c01ee5d024":gradeCatalog?"e493fc4c92205acc7803de8bab26fd87ea4ad1827ea31307379c62a4182fc67b":mummyVariants?"c32e302fe3f6d75a4ba641ef71401b5a1ae917683b4024360dcc365496f2c87c":bathAsync?"eab6058236e4adaf799081005c229179ae8dd64e55997156fed1cd8b0ee454e6":bathMonsters?"5070f61ce911f9e279b03aa764cd9fee2bbd5bf5a00393faa0d4f8659a821123":mummyAsync?"adf78f6722fe1ae8b2fbcc3c4a9e828a2050a210d8b7bd6b528e5b0eb4c8503a":expandedMonsters?"820e7e02d461559c39b4ac82292bab1edf0cd8c3c5359bbb74967c004ea5a189":mimicPoint?"68c8ecbe71e6c009649680735da30bbd261a58cea7fc328235cbf96088a19743":livingArmor?"11d21d52db2fed1c916983051419b85b6d1f016dcef1880854d154349281a7cd":guardman?"d9e0bfed1ad91e0f22102c146f65cb9a786e2d0e52d1dfddc95e59e9d1c8504c":swordContext?"907d6bbb4942482f6819419a4ce0cfc480701f31d8258b9fc7c4ef692ba6c63a":allSwords?"41aa9442957d771ee6512217006f223c01189dab396f3a18109bca5bb9eebf25":swordAppliedPhase?"8c4623f04e9ab864e54d7569eb3bd4904af2b077b17c08e595b4471da02ae67b":swordPhaseReady?"f4cee8cc2ce51439d5eebc47d0609b3d97e98f844acd9db21363e8d64dff2308":swordRoundReady?"da87b5915e21ebce9e533618d212f65f10b3adee88eb0fb3285c0cdded364c15":swordBehaviorReady?"af8053f72dfc21a123419ac24397c6dd453864ed3dd9809ed55074d387859eca":swordControllerRepair?"76295da29e9b9f376cf84879f94935606ac3e6b788e926bdde54096732b72f0d":swordCombatTrace?"fc18943865633a99c2792a3e242a458d324c7925f90b67dee3f7caf5da8d0f28":swordAscTrace?"3a29eb7f9881e45b370ef72dda07b04750d26ade61a638f7828626bafd3a439f":swordResourceTrace?"7ec54a0d30b72449605de420f54bb1b20bf3edb6a4a0a9f6ec99131a6e3cd28d":swordOwnerTrace?"4346e909824dec8a1adeff5e8bf2485e3f0a5159b10270b96d543398aac2dea1":singleSword?"cfa515378497d82c981db55a96d92153a57ec863e020bdfe1d94c337948a8847":nativeMonsterInit?"9eb45dd886fbe6a6d9f4a2dbf30c61259f02f78e79a7288abf1c3bdf3c3d0a63":nativeMonsters?"8650a722034a2fb3afb5de95b50e62f4b6a6f4d08a960401a5d3a73fcb173c2f":dynamicRole?"eb802e871315ce9d6f9ac28cc98f8c075bf82f779a41d46e4da176df2dcd9998":repeat?"ced1c6ed4d1d9cc74ec44a24999f26c5bb15534de25de02729613948bc00aa26":snapshot?"0f21fff3bb3ee40156699681db6887e76fd512c25e119390b1f1c0b6358b9537":TutorialCodeHash))throw new IOException("Loaded tutorial input core mismatch");
   var call=new byte[5];call[0]=0xe8;Array.Copy(BitConverter.GetBytes((hitCatalog?352363072:hitRetry?352363056:hitAsync?352362800:hitRepairExpanded?352362384:hitRepair?352362112:hitDetail?352361568:hitStages?352361312:bothHitBlood?352361008:hitBloodTrace?352360816:soundTrace?352360816:gradeDirect?352360528:gradePath?352360448:gradeCatalog?352360432:mummyVariants?0x15009550:bathAsync?0x150091f0:bathMonsters?0x15009200:mummyAsync?0x15008c00:expandedMonsters?0x15008560:mimicPoint?0x150080f0:livingArmor?0x150080f0:guardman?0x150080f0:swordContext?0x150080e0:allSwords?0x15007e20:swordAppliedPhase?0x15007d30:swordPhaseReady?0x150077c0:swordRoundReady?0x15007000:swordBehaviorReady?0x15006ab0:swordControllerRepair?0x15006580:swordCombatTrace?0x150062b0:swordAscTrace?0x150061e0:swordResourceTrace?0x15006140:swordOwnerTrace?0x15006100:singleSword?0x150060b0:nativeMonsterInit?0x15006000:nativeMonsters?0x15005ff0:dynamicRole?0x15005d10:repeat?0x15005da0:snapshot?0x15005b50:TutorialBridgeRva)-(0x6a5b234+5)),0,call,1,4);
   if(!Read(h,image,0x6a5b234,5).SequenceEqual(call))throw new IOException("Loaded tutorial input bridge mismatch");
   // Require the exact added RW section; no allocation, executable write or
   // arbitrary caller-selected remote address is supported.
   if(seamObservation && (Hash(Read(h,image,0x159dd000,17711))!="b64e806962df2ce0bd4f8a9076aec35f17f20165833e9a778368d6d8e6f62edf" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E8C3DC0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E90E0606129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E81B11370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E8FC06370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E84E23370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E8E8F2370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3663 navigation core mismatch");
   if(seamWallRefresh && (Hash(Read(h,image,0x159dd000,19151))!="6c248cae7e336c7acac0c2bcccc62ed3e728a363176a6f70ef073696cfa3cec8" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E8C3DC0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E9AE0B06129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E88B11370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E86C07370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E8BE23370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E858F3370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3664 seam refresh core mismatch");
   if(seamWallLiveFix && (Hash(Read(h,image,0x159dd000,18431))!="fab4d4512d0d82bd67c6bf7456dc4b3ebd663ce92a5de2d4d22142821f2d2e2b" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E813DD0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E9DE0806129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E86B11370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E84C07370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E89E23370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E838F3370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3664 seam live refresh core mismatch");
   if(seamNativeBuild && (Hash(Read(h,image,0x159dd000,18671))!="494c3eb428e737976311697a8e72bad8cefdbc2646a735d1cb59c263fb07b7de" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E853DC0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E9CE0906129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E8AB10370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E88C06370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E8DE22370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E878F2370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3665 navigation build core mismatch");
   if(seamRegistryFix && (Hash(Read(h,image,0x159dd000,18815))!="dd08378b0f87edf62f168e863e5d90d198b670fa9891e5a581db7e4d669c6bfe" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E853DC0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E95E0A06129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E85B11370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E83C07370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E88E23370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E828F3370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3665 navigation registryfix core mismatch");
   if(seamGeometry && (Hash(Read(h,image,0x159dd000,18847))!="a3eb49c854fd45a2e504b318cf9640e69ad2c664bb79412a243c1ab2dbd2f395" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E843DD0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E97E0A06129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E89B11370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E87C07370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E8CE23370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E868F3370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3666 geometry core mismatch");
   if(seamGround && (Hash(Read(h,image,0x159dd000,22127))!="ea197cccf2286c258edf8f8598e801b37fcd1cc83707027d47f24c99ec2ab7a5" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E8B3DD0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E94E1706129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E80B12370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E8EC07370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E83E24370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E8D8F3370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3667 ground support core mismatch");
   if(seamDoorTransition && (Hash(Read(h,image,0x159dd000,20191))!="7509d1c0fa947b87aebee558bb5ab3a4dce37f6d313493bea3cf81c696d242e7" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E8702C600F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8CACA0512" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E813DD0512" ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E9BE0F06129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E86B11370F" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E84C07370F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E89E23370F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E838F3370F" ||
       Convert.ToHexString(Read(h,image,0x303d18d,6))!="E8EE0C9A1290"))
    throw new IOException("Loaded 3670 door transition core mismatch");
   if(fixedLayout && !seamObservation && !seamWallRefresh && !seamWallLiveFix && !seamNativeBuild && !seamRegistryFix && !seamGeometry && !seamGround && !seamDoorTransition && (Hash(Read(h,image,0x159dd000,11535))!=(nativeBluePedestal?"da2a778b282d727984aca8354ad8150d6a91de6e4d89df41cc26982ad2faf9d1":"39d88f20c9c7bd8eeee50cee1e814b70470486f4130bdea01b8b5c1c232cd663") ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!=(mapStashJeweler?"E880BA620F":ruins2x2?"E8E02F610F":(ruins3x3||ruins5x5)?"E84085600F":"E8702C600F") ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!=(mapStashJeweler?(highRollerLoot?"E8AA5D0812":"E84A5F0812"):ruins2x2?"E86ACF0612":ruins5x5?"E8BA240612":ruins3x3?"E84A260612":ruinsSky?"E82AF10512":"E8CACA0512") ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!=(mapStashJeweler?(highRollerLoot?"E803630812":"E8A3640812"):ruins2x2?"E8C3D30612":ruins5x5?"E813290612":ruins3x3?"E8A32A0612":ruinsSky?"E8C3F70512":"E8C3CF0512") ||
       Convert.ToHexString(Read(h,image,0x3980ebd,7))!="E9EEED05129090" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!=(mapStashJeweler?(highRollerLoot?"E8CBA7390F":"E84B9A390F"):ruins2x2?"E8FB07380F":ruins5x5?"E81B5D370F":ruins3x3?"E8AB65370F":"E8FBFF360F") ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!=(highRollerMonsters?(highRollerLoot?"E8CC793A0F":"E84C3A3A0F"):"E81CF6360F") ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!=(highRollerMonsters?(highRollerLoot?"E8FE973A0F":"E84E583A0F"):"E86E10370F") ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!=(highRollerMonsters?(highRollerLoot?"E888673B0F":"E8D8273B0F"):"E8B8DF370F")))
    throw new IOException("Loaded 3661 fixed-layout core mismatch");
   if(highRollerMonsters && Hash(Read(h,image,0x159e2520,940))!="bddc4a28f7ab6536f17bb751eecc354c0e74a079bd61581bb1249ac0ae0787fa")
    throw new IOException("Loaded 3686 monster-grade core mismatch");
   if(ruins3x3 && Hash(Read(h,image,0x159e28d0,24392))!="da26888c45bd3253714faa16f5493555469fd493e6e9ff2364690940fdb7005b")
    throw new IOException("Loaded 3687 eight-module layout core mismatch");
   if(ruinsCullRefresh && (Convert.ToHexString(Read(h,image,0x3980ec7,5))!=(mapStashJeweler?(highRollerLoot?"E814920812":"E8B4810812"):"E8D4BD0612") || Hash(Read(h,image,0x159ecca0,1744))!="055cf8c6b7782b27aa1925c8e40fa1901d0ccc552935cf730dbb9f86df45e9bc"))
    throw new IOException("Loaded 3693 native cull refresh core mismatch");
   if(ruinsNav512 && (Convert.ToHexString(Read(h,image,0x5976ddb,5))!=(mapStashJeweler?(highRollerLoot?"E8502F0910":"E8F01E0910"):"E8105B0710") || Hash(Read(h,image,0x159ec8f0,940))!=(ruins2x2?"ea702aaf43a1be59557dbc7a40e9b2e4f47cafccedf0134883e870c22b062b74":"10254266cbce9d78f2a89e7098a3193caf58786721ccf479c0cc971543710dc8")))
    throw new IOException("Loaded 3690 navigation capacity core mismatch");
   if(ruins5x5 && Hash(Read(h,image,0x159e28d0,40984))!="bbcc31977bb6abdd9730de2ccb143cbeaf3ec3e04a4cd9e487e89914440e7aa9")
    throw new IOException("Loaded 3688 five-by-five layout core mismatch");
   if(ruinsNearbyTrace && Hash(Read(h,image,0x159eeda0,8876))!="adbe40c5bdad780c68958a6eb74c48eb0f86ee4f873d709f97908ffbadaabca1")throw new IOException("Loaded 3699 trace core mismatch");
   if(ruinsNearby && (Convert.ToHexString(Read(h,image,0x6833849,5))!=(ruinsNearbyTrace?"E892B71B0F":"E8629D1B0F") || Hash(Read(h,image,0x159ed370,6704))!="2f5d4e5cdc79fd440026447c122d23f69b4916822f346432f0b6f9960398a270"))throw new IOException("Loaded 3698 nearby streaming core mismatch");
   if(ruins2x2 && Hash(Read(h,image,0x159ed370,17400))!="c3f2d3b749f8386aa96de947b8c8e7b4cd0c6a1f1fa69f1805daf83d5c68ee07")throw new IOException("Loaded 3694 2x2 layout mismatch");
   if(mapStashJeweler && (
       Hash(Read(h,image,0x159fb060,1580))!="301903532ff47893788ab93b44aee97c29a0a2ed716bd936b9dcc843bf0f9e28" ||
       Convert.ToHexString(Read(h,image,0x6b559b4,5))!="E8D7FDEA0E" ||
       Convert.ToHexString(Read(h,image,0x6b4a365,5))!="E856B4EB0E" ||
       Convert.ToHexString(Read(h,image,0x6b55aba,5))!="E831FDEA0E" ||
       Convert.ToHexString(Read(h,image,0x6b4aad0,5))!="E88BADEB0E" ||
       Convert.ToHexString(Read(h,image,0x6b4ab0e,5))!="E8BDADEB0E" ||
       Convert.ToHexString(Read(h,image,0x6b4a250,5))!="E8DBBDEB0E" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E880BA620F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!=(highRollerLoot?"E8AA5D0812":"E84A5F0812") ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!=(highRollerLoot?"E803630812":"E8A3640812") ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!=(highRollerLoot?"E8CBA7390F":"E84B9A390F") ||
       Convert.ToHexString(Read(h,image,0x5976ddb,5))!=(highRollerLoot?"E8502F0910":"E8F01E0910") ||
       Convert.ToHexString(Read(h,image,0x3980ec7,5))!=(highRollerLoot?"E814920812":"E8B4810812") ||
       Convert.ToHexString(Read(h,image,0x6b559bc,5))!="84C00F1F00" ||
       Convert.ToHexString(Read(h,image,0x6b4a36a,5))!="84C00F1F00" ||
       Convert.ToHexString(Read(h,image,0x3980eaa,5))!="E8F19A0712" ||
       Convert.ToHexString(Read(h,image,0x3980f3c,5))!="E83F9B0712" ||
       Convert.ToHexString(Read(h,image,0x6b3f7d8,5))!="E8E3B6EB0E" ||
       Convert.ToHexString(Read(h,image,0x6829ec9,5))!="E8A2101D0F" ||
       Convert.ToHexString(Read(h,image,0x6b4ab41,5))!="E81A05EB0E" ||
       Hash(Read(h,image,0x159fb690,3416))!="a0ad394865f838438f0ebf35f2de974106217bbc26324e8380042a35ad41c65c" ||
       (!craftStones&&Convert.ToHexString(Read(h,image,0x2c9e570,6))!=(affixRework?"E89B0BD61290":"E81BD1D51290")) ||
       Hash(Read(h,image,0x159ed370,53928))!="0e15a541c2747e5fba70fb0c9ffcb753300ab8fb5bc85c2e29b0ef331c4d6485" ||
       Hash(Read(h,image,0x159fa620,2196))!="0fbd940f8ee468a71e778c96bb7c9e40d2413479e546eb85434793761638fc19" ||
       Hash(Read(h,image,0x159faec0,408))!="c3b1831511defaaddca158784733f87d8611c1058d059412004070a030ac486b"))
    throw new IOException("Loaded 3704 map/jeweler candidate mismatch");
   if(affixRework && (
       Hash(Read(h,image,0x159fc3f0,8692))!="e3b10f170f11b5fbc664ae562ed633665e3aa01a50f524f4bb7008e364b16850" ||
       Hash(Read(h,image,0x159ff110,9044))!="77ecf9a204766eec5d5f6e2b3b0c947650f5884b7228f046cebab9e184ce0094" ||
       (!craftStones&&(
       Convert.ToHexString(Read(h,image,0x6cbc44a,5))!="E8C135D40E" ||
       Convert.ToHexString(Read(h,image,0x6cbb180,5))!="E99B48D40E" ||
       Convert.ToHexString(Read(h,image,0x6c85c0f,5))!="E81C9ED70E" ||
       Convert.ToHexString(Read(h,image,0x6cc652d,5))!="E81E9BD30E" ||
       Convert.ToHexString(Read(h,image,0x6cb8ca3,5))!="E8B876D40E" ||
       Convert.ToHexString(Read(h,image,0x6cb8d66,5))!="E8D577D40E" ||
       Convert.ToHexString(Read(h,image,0x6771179,5))!="E842F4280F" ||
       Convert.ToHexString(Read(h,image,0x67711d7,5))!="E854F6280F")) ||
       Convert.ToHexString(Read(h,image,0x6b1ebb8,5))!="E8E3CBFEFF" ||
       Convert.ToHexString(Read(h,image,0x6c7fd5c,5))!="E82F0FFEFF" ||
       Convert.ToHexString(Read(h,image,0x6cbae3d,7))!="FE895B07000090"))
    throw new IOException("Loaded 3711 affix operation registry candidate mismatch");
   if(craftStones && (
       Hash(Read(h,image,0x15a01470,14324))!="f75d782f938c43d27530f0a3426751be68299532bca0c76962314b5c3daa3e21" ||
       Convert.ToHexString(Read(h,image,0x2c9e570,6))!="E8DB30D61290" ||
       Convert.ToHexString(Read(h,image,0x6cbc425,5))!="E84650D40E" ||
       Convert.ToHexString(Read(h,image,0x6cbc44a,5))!="E8C15BD40E" ||
       Convert.ToHexString(Read(h,image,0x6cbb180,5))!="E99B6ED40E" ||
       Convert.ToHexString(Read(h,image,0x6c85c0f,5))!="E81CC4D70E" ||
       Convert.ToHexString(Read(h,image,0x6cc652d,5))!="E8CEC1D30E" ||
       Convert.ToHexString(Read(h,image,0x6cb8ca3,5))!="E8F89CD40E" ||
       Convert.ToHexString(Read(h,image,0x6cb8d66,5))!="E8A59DD40E" ||
       Convert.ToHexString(Read(h,image,0x6771179,5))!="E8121A290F" ||
       Convert.ToHexString(Read(h,image,0x67711d7,5))!="E8B41B290F"))
    throw new IOException("Loaded 3712 craft stone candidate mismatch");
   if(craftStonesPopup && (
       Hash(Read(h,image,0x15a04c70,330))!="7edbbe506e3e1b4400894120680dd0319fd8515d24008fc7c8c857cd7ef6faf9" ||
       Convert.ToHexString(Read(h,image,0x6d9b4d6,5))!="E89597C60E"))
    throw new IOException("Loaded 3712 constraint popup candidate mismatch");
   if(highRollerEntry && (
       Hash(Read(h,image,0x15a04dc0,1474))!="d49bcf72f92b2592c657d7fb842df08076f8e92286dd9aec1ad4a5dc69db4b25" ||
       Convert.ToHexString(Read(h,image,0x63b70c5,5))!=(highRollerLoot?"E97683670F":"E9F6DC640F") ||
       Hash(Read(h,image,0x15a05390,164))!="6d0b058f6ab836e80490cf604f9aba6303c66b57f0cdb3ddb8177782b7ebc0bc" ||
       Convert.ToHexString(Read(h,image,0x66b5ddf,5))!="E8ACF5340F"))
    throw new IOException("Loaded 3713 High Roller entry candidate mismatch");
   if(highRollerLoot && (
       Hash(Read(h,image,0x15a05550,73284))!="8be52fc23a7756d241d61fd686665eb738247fad200a443e86bd3ccfbc09b9af" ||
       Hash(Read(h,image,0x15a173a0,35475))!="60af7a6140d8b07cc137349cf565f22b82daf0ba64e542e15ca004c68c7a3398" ||
       Hash(Read(h,image,0x15a1fe40,34643))!="a6cc8cebe0dcb5e9935363f9d0dc668959bb9db7065edf5e5714874df2314b45" ||
       Hash(Read(h,image,0x15a285a0,28310))!="96ae410eab8d45bb5bd57603dc9dacd5499037d0f221b0281f212f15a738491a" ||
       Hash(Read(h,image,0x15a2f440,37060))!="a2abbbd3bdb522fad87268663b45c740ce4dfb9e87cfd53b66135b50e29b4937" ||
       Hash(Read(h,image,0x15a38510,9540))!="6df6a3ca22d9141b74ab73288ded36f897e71f9cfd9fc303b3508722f1966375" ||
       Hash(Read(h,image,0x15a3aa60,896))!="f421935d3ac489d870063f69c049d23f7b54668e14841880c61fec80fd25f2d8" ||
       Hash(Read(h,image,0x15a3ade0,98456))!="96207a70eac7e466fa58ee114d9560f38c43577318adb1e9145b5184f285fa0a" ||
       Convert.ToHexString(Read(h,image,0x6b559b4,5))!="E8D7FDEA0E" ||
       Convert.ToHexString(Read(h,image,0x6b4a365,5))!="E856B4EB0E" ||
       Convert.ToHexString(Read(h,image,0x6b55aba,5))!="E831FDEA0E" ||
       Convert.ToHexString(Read(h,image,0x6b4aad0,5))!="E88BADEB0E" ||
       Convert.ToHexString(Read(h,image,0x6b4ab0e,5))!="E8BDADEB0E" ||
       Convert.ToHexString(Read(h,image,0x6b4a250,5))!="E8DBBDEB0E" ||
       Convert.ToHexString(Read(h,image,0x63da5cb,5))!="E880BA620F" ||
       Convert.ToHexString(Read(h,image,0x3980e21,5))!="E8AA5D0812" ||
       Convert.ToHexString(Read(h,image,0x3980eb8,5))!="E803630812" ||
       Convert.ToHexString(Read(h,image,0x666eda0,5))!="E8CBA7390F" ||
       Convert.ToHexString(Read(h,image,0x5976ddb,5))!="E8502F0910" ||
       Convert.ToHexString(Read(h,image,0x3980ec7,5))!="E814920812" ||
       Convert.ToHexString(Read(h,image,0x666f9cf,5))!="E8CC793A0F" ||
       Convert.ToHexString(Read(h,image,0x666df9d,5))!="E8FE973A0F" ||
       Convert.ToHexString(Read(h,image,0x6661073,5))!="E888673B0F" ||
       Convert.ToHexString(Read(h,image,0x6671338,5))!="E803EB3A0F" ||
       Convert.ToHexString(Read(h,image,0x6724c16,5))!="E8F5B22F0F" ||
       Convert.ToHexString(Read(h,image,0x1500595d,5))!="E83E2CA200" ||
       Convert.ToHexString(Read(h,image,0x15005d74,5))!="E8B728A200" ||
       Convert.ToHexString(Read(h,image,0x15007f14,5))!="E81707A200" ||
       Convert.ToHexString(Read(h,image,0x63b70c5,5))!="E97683670F" ||
       Convert.ToHexString(Read(h,image,0x150012bf,5))!="E87C78A300" ||
       Convert.ToHexString(Read(h,image,0x15009f42,5))!="E809FAA200" ||
       Convert.ToHexString(Read(h,image,0x6376ccd,5))!="E88E3D6C0F" ||
       Convert.ToHexString(Read(h,image,0x63763de,5))!="E8ED466C0F" ||
       Convert.ToHexString(Read(h,image,0x30a000e,5))!="E8BD949A12" ||
       Convert.ToHexString(Read(h,image,0x1500a267,5))!="E96456A300" ||
       Hash(Read(h,image,0x15a05440,260))!="95984f9bd45d1eda7b16abb8edba627381bd248c7bcb1e1be3fd5d0a8c64fb9c"))
    throw new IOException("Loaded 3714 loot candidate mismatch");
   if(affixRework && (
       Hash(Read(h,image,0x159fe5f0,2836))!="05f4ec166f6c8abdc80604502af2d78828a6429eee825cb0897d2b49f91404a1" ||
       Convert.ToHexString(Read(h,image,0x61d7cc5,5))!="E92669820F"))
    throw new IOException("Loaded 3711 equipped-panel candidate mismatch");
   int expectedSections=fixedLayout?17:16;
   var header=Read(h,image,0,fixedLayout?2048:1536);int pe=BitConverter.ToInt32(header,60),table=pe+24+BitConverter.ToUInt16(header,pe+20);bool found=false;
   if(BitConverter.ToUInt16(header,pe+6)!=expectedSections)throw new IOException("Client3006 section identity mismatch");
   for(int i=0;i<expectedSections;i++){int q=table+i*40;if(BitConverter.ToUInt32(header,q+12)==0x14523000&&BitConverter.ToUInt32(header,q+8)==(snapshot?0xadd000:0xa000)&&BitConverter.ToUInt32(header,q+36)==0xc0000040)found=true;}
   if(!found)throw new IOException("Exact tutorial input section missing");
   if(monsterTableBinding!=null)monsterTableBinding(ruinsMonster512);
   return h;
  }catch{CloseHandle(h);throw;}
 }
 public static string PublishTutorial3006(int pid,long ticks,ulong nonce,uint level,ulong revision,string[] values,byte[] loadout){return PublishTutorialBound(pid,ticks,nonce,level,revision,values,loadout,false);}
 public static string PublishTutorial3032(int pid,long ticks,ulong nonce,uint level,ulong revision,string[] values,byte[] loadout){return PublishTutorialBound(pid,ticks,nonce,level,revision,values,loadout,true);}
 public static byte[] TutorialSourceRoute3053(ulong nonce,string sourcePath,string matchId){
  string full=Path.GetFullPath(sourcePath),prefix=@".\runtime\runs\";
  if(nonce==0||!full.StartsWith(prefix,StringComparison.OrdinalIgnoreCase)||Path.GetFileName(full)!="native-current-input.bin"||full.Length>258||!Guid.TryParse(matchId,out _))throw new ArgumentException("Controlled tutorial source path/match required");
  if((File.GetAttributes(full)&FileAttributes.ReparsePoint)!=0)throw new IOException("Tutorial source reparse point refused");
  byte[] data=new byte[592];Array.Copy(BitConverter.GetBytes(1UL),data,8);Array.Copy(BitConverter.GetBytes(nonce),0,data,8,8);
  byte[] path=Encoding.Unicode.GetBytes(full+"\0");Array.Copy(BitConverter.GetBytes(full.Length+1),0,data,48,4);Array.Copy(path,0,data,56,path.Length);
  using(var sha=SHA256.Create())Array.Copy(sha.ComputeHash(Encoding.UTF8.GetBytes(matchId)),0,data,576,16);
  return data;
 }
 // Arm the same one-time route while the player is still in the lobby.
 // Follow-selection native input adopts the first actually published match.
 public static byte[] TutorialSourceRouteForStart3053(ulong nonce,string sourcePath){
  string full=Path.GetFullPath(sourcePath),prefix=@".\candidates\3745-rglike-1\runtime\runs\";
  if(nonce==0||!full.StartsWith(prefix,StringComparison.OrdinalIgnoreCase)||Path.GetFileName(full)!="native-current-input.bin"||full.Length>258)
   throw new ArgumentException("Controlled tutorial source path required");
  var directory=Path.GetDirectoryName(full);
  if((File.GetAttributes(directory)&FileAttributes.ReparsePoint)!=0||File.Exists(full))
   throw new IOException("Start route requires an unpublished source in the controlled run");
  byte[] data=new byte[592];Array.Copy(BitConverter.GetBytes(1UL),data,8);Array.Copy(BitConverter.GetBytes(nonce),0,data,8,8);
  byte[] path=Encoding.Unicode.GetBytes(full+"\0");Array.Copy(BitConverter.GetBytes(full.Length+1),0,data,48,4);Array.Copy(path,0,data,56,path.Length);
  return data;
 }
 public static string PublishTutorialRouteForStart3053(int pid,long ticks,ulong nonce,uint level,ulong revision,string[] values,byte[] loadout,string sourcePath){
  return PublishTutorialBound(pid,ticks,nonce,level,revision,values,loadout,true,TutorialSourceRouteForStart3053(nonce,sourcePath));
 }
 public static string PublishTutorial3053(int pid,long ticks,ulong nonce,uint level,ulong revision,string[] values,byte[] loadout,string sourcePath,string matchId){return PublishTutorialBound(pid,ticks,nonce,level,revision,values,loadout,true,TutorialSourceRoute3053(nonce,sourcePath,matchId));}
 public static object InspectTutorialSourceRoute3656(int pid,long ticks,ulong nonce,string sourcePath,string matchId){
  var expected=TutorialSourceRoute3053(nonce,sourcePath,matchId);
  IntPtr image;var h=TutorialHandle(pid,ticks,false,out image,true);
  try{
   if(Convert.ToHexString(Read(h,image,0x666f9d7,5))!="E88CB2990E" ||
      Convert.ToHexString(Read(h,image,0x666eda0,5))!="E8D9BE990E")
    throw new IOException("Loaded 3656 portal calls mismatch");
   var first=Read(h,image,0x1452c500,592);
   var second=Read(h,image,0x1452c500,592);
   if(!first.SequenceEqual(second))throw new IOException("Tutorial source route changing");
   if(second.All(b=>b==0)){
    if(Read(h,image,0x14523000,0x1c000).Any(b=>b!=0))
     throw new IOException("Tutorial route missing but input region is not pristine");
    return new {Pristine=true,Generation=0UL,Status=0UL};
   }
   if(!expected.Take(16).SequenceEqual(second.Take(16)) ||
      !expected.Skip(48).SequenceEqual(second.Skip(48)))
    throw new IOException("Existing tutorial source route identity mismatch");
   return new {Pristine=false,Generation=BitConverter.ToUInt64(second,16),Status=BitConverter.ToUInt64(second,40)};
  }finally{CloseHandle(h);}
 }
 static string PublishTutorialBound(int pid,long ticks,ulong nonce,uint level,ulong revision,string[] values,byte[] loadout,bool snapshot,byte[] route=null){
  if(loadout==null||loadout.Length!=0x9000||BitConverter.ToUInt64(loadout,0)!=0||BitConverter.ToUInt64(loadout,8)!=nonce||BitConverter.ToUInt32(loadout,0x44)!=1031)throw new ArgumentException("Bound native loadout required");
  var role=Payload(nonce,level,values);Array.Copy(BitConverter.GetBytes(1UL),role,8);
  var state=new byte[704];Array.Copy(BitConverter.GetBytes(nonce),0,state,8,8);Array.Copy(BitConverter.GetBytes(revision),0,state,88,8);Array.Copy(role,0,state,96,role.Length);
  IntPtr image;var h=TutorialHandle(pid,ticks,true,out image,snapshot);
  try{
   if(Read(h,image,0x14523000,snapshot?0x1c000:0xa000).Any(b=>b!=0))throw new IOException("Tutorial input already published or consumed");
   Write(h,image,0x14523000,loadout);Write(h,image,TutorialStateRva,state);
   if(route!=null){Write(h,image,0x1452c500,route);if(!Read(h,image,0x1452c500,route.Length).SequenceEqual(route))throw new IOException("Live source route readback failed");}
   if(!Read(h,image,0x14523000,loadout.Length).SequenceEqual(loadout)||!Read(h,image,TutorialStateRva,state.Length).SequenceEqual(state))throw new IOException("Tutorial input readback failed; stop owned client before retry");
   Write(h,image,0x14523000,BitConverter.GetBytes(1UL));
   Write(h,image,TutorialStateRva,BitConverter.GetBytes(1UL));
   Array.Copy(BitConverter.GetBytes(1UL),state,8);
   if(!Read(h,image,TutorialStateRva,state.Length).SequenceEqual(state))throw new IOException("Tutorial enable readback failed; stop owned client before retry");
   return Hash(state);
  }finally{CloseHandle(h);}
 }
 public static byte[] ReadTutorialTrace3006(int pid,long ticks){
  IntPtr image;var h=TutorialHandle(pid,ticks,false,out image);
  try{byte[] first=Read(h,image,TutorialStateRva,704),second=Read(h,image,TutorialStateRva,704);if(!first.SequenceEqual(second)||(BitConverter.ToUInt64(second,16)&1)!=0)throw new IOException("Tutorial trace changing; no stable observation");return second;}finally{CloseHandle(h);}
 }
 public static byte[] ReadTutorialTrace3032(int pid,long ticks){
  IntPtr image;var h=TutorialHandle(pid,ticks,false,out image,true);
  try{byte[] first=Read(h,image,TutorialStateRva,704),second=Read(h,image,TutorialStateRva,704);if(!first.SequenceEqual(second)||(BitConverter.ToUInt64(second,16)&1)!=0)throw new IOException("Tutorial trace changing; no stable observation");return second;}finally{CloseHandle(h);}
 }
 public static object WithTutorialMonsterTableReader3689(int pid,long ticks,Func<IntPtr,ulong,bool,object> reader){
  if(reader==null)throw new ArgumentNullException("reader");
  bool expanded=false;IntPtr image;var h=TutorialHandle(pid,ticks,false,out image,true,value=>expanded=value);
  try{var result=reader(h,unchecked((ulong)image.ToInt64()),expanded);
   if(expanded && result is System.Collections.Generic.Dictionary<string,object> row && row.ContainsKey("actors")){
    try{row["grades"]=GradeSample3744(h,image);}catch(IOException){row["grades"]=null;}
   }return result;}finally{CloseHandle(h);}
 }
 public static object WithTutorialSnapshotReader3032(int pid,long ticks,Func<IntPtr,ulong,object> reader){
  if(reader==null)throw new ArgumentNullException("reader");IntPtr image;var h=TutorialHandle(pid,ticks,false,out image,true);
  try{return reader(h,unchecked((ulong)image.ToInt64()));}finally{CloseHandle(h);}
 }
 public static string PublishFull(int pid,long startUtcTicks,string expectedHash,ulong nonce,uint level,string[] values,byte[] loadout){
  if(loadout==null||loadout.Length!=0x9000||BitConverter.ToUInt64(loadout,0)!=0||BitConverter.ToUInt64(loadout,8)!=nonce||BitConverter.ToUInt32(loadout,0x44)!=1031)throw new ArgumentException("Bound full loadout required");
  if(pid<=0||expectedHash==null||expectedHash.Length!=64)throw new ArgumentException("Expected host identity unavailable");
  byte[] payload=Payload(nonce,level,values);
  var h=OpenProcess(0x1038,false,pid);if(h==IntPtr.Zero)throw new IOException("Owned host handle unavailable");
  try{
   long created,exit,kernel,user;if(!GetProcessTimes(h,out created,out exit,out kernel,out user)||DateTime.FromFileTimeUtc(created).Ticks!=startUtcTicks)throw new IOException("Owned host start mismatch");
   var name=new StringBuilder(32768);uint size=32768;
   if(!QueryFullProcessImageName(h,0,name,ref size)||!String.Equals(Path.GetFullPath(name.ToString()),HostPath,StringComparison.OrdinalIgnoreCase))throw new IOException("Owned host path mismatch");
   string actual;using(var stream=File.OpenRead(HostPath))using(var sha=SHA256.Create())actual=Convert.ToHexString(sha.ComputeHash(stream)).ToLowerInvariant();
   if(!String.Equals(actual,expectedHash,StringComparison.Ordinal))throw new IOException("Owned host file hash mismatch");
   IntPtr image;using(var process=Process.GetProcessById(pid))image=process.MainModule.BaseAddress;
   if(!GetProcessTimes(h,out created,out exit,out kernel,out user)||DateTime.FromFileTimeUtc(created).Ticks!=startUtcTicks)throw new IOException("Owned host changed before publication");
   if(Hash(Read(h,image,CodeRva,CodeBytes))!=CodeHash)throw new IOException("Loaded role core mismatch");
   byte[] call=new byte[5];call[0]=0xe8;Array.Copy(BitConverter.GetBytes(CodeRva+((CodeBytes+15)/16*16)-(LookupCallRva+5)),0,call,1,4);
   if(!Read(h,image,LookupCallRva,5).SequenceEqual(call))throw new IOException("Loaded role lookup bridge mismatch");
   var current=Read(h,image,CurrentRva,16);
   if(BitConverter.ToUInt64(current,0)!=1||BitConverter.ToUInt64(current,8)!=nonce)throw new IOException("Owned diagnostic nonce mismatch");
   if(Read(h,image,RecordRva,608).Any(b=>b!=0))throw new IOException("Role record already published or consumed");
   // Establish chronology using the existing native query observer. This is
   // before enable, not an inference from a later phase or cached account value.
   var query=Read(h,image,0x10a57c00,512);
   if(!Read(h,image,0x10a57c00,512).SequenceEqual(query)||BitConverter.ToUInt32(query,0x20)!=0||(BitConverter.ToUInt64(query,0x30)&1)!=0)throw new IOException("Native query chronology unstable");
   QueryEventsBeforePublication=BitConverter.ToUInt64(query,0);
   PriorQueryAccountMatchesPublished=false;
   int keyUnits=BitConverter.ToInt32(query,0x48);
   if(QueryEventsBeforePublication>0&&(BitConverter.ToUInt64(query,0x50)&1)!=0&&keyUnits>=2&&keyUnits<=64)
    PriorQueryAccountMatchesPublished=String.Equals(Encoding.Unicode.GetString(query,0x58,(keyUnits-1)*2),values[0],StringComparison.Ordinal);
   // 1031 payload ends8390;8400..9000 is a disjoint native observation tail.
   // Preserve prepublication observations instead of clearing them on publish.
   byte[] input=loadout.Take(0x8400).ToArray();
   if(Read(h,image,0x14523000,input.Length).Any(b=>b!=0))throw new IOException("Selected loadout record already published or consumed");
   Write(h,image,0x14523000,input);
   if(!Read(h,image,0x14523000,input.Length).SequenceEqual(input))throw new IOException("Loadout data readback mismatch; stop this host");
   // enable remains zero while publishing; consumer never waits on GameThread.
   Write(h,image,RecordRva,payload);
   if(!Read(h,image,RecordRva,608).SequenceEqual(payload))throw new IOException("Role data readback mismatch; stop this host");
   Write(h,image,0x14523000,BitConverter.GetBytes(1UL));Array.Copy(BitConverter.GetBytes(1UL),loadout,8);
   Array.Copy(loadout,input,input.Length);
   if(!Read(h,image,0x14523000,input.Length).SequenceEqual(input))throw new IOException("Loadout enable readback mismatch; stop this host");
   LoadoutRecordSHA256=Hash(loadout);
   Write(h,image,RecordRva,BitConverter.GetBytes(1UL));Array.Copy(BitConverter.GetBytes(1UL),payload,8);
   if(!Read(h,image,RecordRva,608).SequenceEqual(payload))throw new IOException("Role enable readback mismatch; stop this host");
   return Hash(payload);
  }finally{CloseHandle(h);}
 }

 public static object ReadLayout3652(int pid,long ticks,ulong nonce){
  IntPtr image;var handle=TutorialHandle(pid,ticks,false,out image,true);
  try {
   Func<ulong,int,int,byte[]> read=(address,offset,size)=>Read(handle,new IntPtr(unchecked((long)address)),offset,size);
   Func<ulong,int,ulong> pointer=(address,offset)=>BitConverter.ToUInt64(read(address,offset,8),0);
   ulong module=unchecked((ulong)image.ToInt64());
   var record=Read(handle,image,0x14561000,72);
   if(BitConverter.ToUInt64(record,0)!=1 || BitConverter.ToUInt64(record,8)!=nonce || BitConverter.ToUInt64(record,24)!=2)throw new IOException("Matching completed observation required");
   ulong world=BitConverter.ToUInt64(record,32), gs=BitConverter.ToUInt64(record,40), cls=BitConverter.ToUInt64(record,48);
   if(world<0x10000 || gs<0x10000 || cls<0x10000 || pointer(world,0x1b0)!=gs || pointer(gs,0x10)!=cls)throw new IOException("Observed World/GameState binding changed");
   ulong canonical=pointer(module,0xe423c58);
   if(canonical<0x10000)throw new IOException("Canonical DungeonGameState unavailable");
   int depth=BitConverter.ToInt32(read(canonical,0x38,4),0), actualDepth=BitConverter.ToInt32(read(cls,0x38,4),0);
   ulong chain=pointer(cls,0x30);
   if(depth<0 || actualDepth<depth || actualDepth>128 || chain<0x10000 || pointer(chain,depth*8)!=canonical+0x30 || pointer(chain,actualDepth*8)!=cls+0x30)throw new IOException("DungeonGameState class compatibility not established");
   var version=read(gs,0xb48,12);var slots=read(gs,0xbb8,16);var levels=read(world,0x1c8,16);
   int slotCount=BitConverter.ToInt32(slots,8), levelCount=BitConverter.ToInt32(levels,8);
   if(slotCount<0 || slotCount>256 || BitConverter.ToInt32(slots,12)<slotCount || (slotCount>0 && BitConverter.ToUInt64(slots,0)<0x10000))throw new IOException("LayoutSlots bounds");
   if(levelCount<0 || levelCount>256 || BitConverter.ToInt32(levels,12)<levelCount || (levelCount>0 && BitConverter.ToUInt64(levels,0)<0x10000))throw new IOException("World.Levels bounds");
   var levelBytes=levelCount==0?new byte[0]:read(BitConverter.ToUInt64(levels,0),0,levelCount*8);
   var levelRows=new System.Collections.Generic.List<object>();
   for(int i=0;i<levelCount;i++){
    ulong level=BitConverter.ToUInt64(levelBytes,i*8);if(level<0x10000)throw new IOException("Invalid World.Levels member");
    var header=read(level,0,40);ulong outer=BitConverter.ToUInt64(header,32);string name=null, className=null;
    ulong levelClass=BitConverter.ToUInt64(header,16);if(levelClass>=0x10000)DndRuntimeInputGraphScanner.TryReadNativeFName(handle,module,pointer(levelClass,0x18),out className);
    if(className!="Level")throw new IOException("World.Levels member is not a verified Level");
    if(outer>=0x10000)DndRuntimeInputGraphScanner.TryReadNativeFName(handle,module,pointer(outer,0x18),out name);
    levelRows.Add(new {Address=level,PackageName=name,NativeWorld=pointer(level,0xc8)});
   }
   var phase=read(gs,0x378,1)[0];var ready=read(gs,0x991,1)[0];var dimensions=read(gs,0x984,8);var current=pointer(gs,0x740);
   if(!record.SequenceEqual(Read(handle,image,0x14561000,72)) || pointer(world,0x1b0)!=gs || pointer(gs,0x10)!=cls || !version.SequenceEqual(read(gs,0xb48,12)) || !slots.SequenceEqual(read(gs,0xbb8,16)) || !levels.SequenceEqual(read(world,0x1c8,16)) || (levelCount>0 && !levelBytes.SequenceEqual(read(BitConverter.ToUInt64(levels,0),0,levelCount*8))))throw new IOException("World/layout changed during sample");
   return new {World=world,GameState=gs,Class=cls,CanonicalClass=canonical,Generation=BitConverter.ToUInt32(version,0),LocalGeneration=BitConverter.ToUInt32(version,4),HasLocalInput=version[8],Phase=phase,Ready991=ready,DimensionsHex=Convert.ToHexString(dimensions),CurrentResource=current,SlotCount=slotCount,SlotsHeaderHex=Convert.ToHexString(slots),LevelCount=levelCount,Levels=levelRows};
  } finally {CloseHandle(handle);}
 }

 public static object ReadPortal3656(int pid,long ticks){
  return ReadPortalScope(pid,ticks,"E88CB2990E","E8D9BE990E",3781325054843315562UL);
 }
 public static object ReadSeam3663(int pid,long ticks,bool navBuild=false,bool geometry=false,bool doorTransition=false){
  IntPtr image;var handle=TutorialHandle(pid,ticks,false,out image,true);
  try{
   var sampleCount=BitConverter.ToInt32(Read(handle,image,0x1456a004,4),0);
   if(sampleCount<0||sampleCount>8)throw new IOException("Seam observation sample bounds");
   var samples=new object[sampleCount];
   if(sampleCount!=0){
    var rows=Read(handle,image,0x1456a050,sampleCount*136);
    var points=geometry?Read(handle,image,0x1456a490,sampleCount*1584):null;
    for(int n=0;n<sampleCount;n++){
     int at=n*136;
     var paths=new object[4];
     var door=new[]{BitConverter.ToDouble(rows,at+16),BitConverter.ToDouble(rows,at+24),BitConverter.ToDouble(rows,at+32)};
     for(int p=0;p<4;p++){
      int o=at+40+p*24;
      var coordinates=new double[0][];
      bool truncated=false;
      if(points!=null){
       int g=n*1584+p*392;
       int count=BitConverter.ToInt32(points,g+384);
       if(count<0||count>16)throw new IOException("Seam path point bounds");
       truncated=BitConverter.ToUInt32(points,g+388)!=0;
       coordinates=new double[count][];
       for(int j=0;j<count;j++){
        int v=g+j*24;
        coordinates[j]=new[]{BitConverter.ToDouble(points,v),BitConverter.ToDouble(points,v+8),BitConverter.ToDouble(points,v+16)};
       }
      }
      int fromY=p==0?-400:p==1?400:p==2?-180:180;
      int toY=p==0||p==3?-180:180;
      paths[p]=new { QueryStart=new[]{door[0],door[1]+fromY,door[2]+90}, QueryGoal=new[]{door[0],door[1]+toY,door[2]+90}, Coordinates=coordinates, Truncated=truncated, Status=BitConverter.ToUInt32(rows,o), Points=BitConverter.ToUInt32(rows,o+4),
       CrossedSeam=BitConverter.ToUInt32(rows,o+8)!=0, CrossingX=BitConverter.ToDouble(rows,o+16)};
     }
     ulong name=BitConverter.ToUInt64(rows,at+8);
     string agent=null;
     DndRuntimeInputGraphScanner.TryReadNativeFName(handle,unchecked((ulong)image.ToInt64()),name,out agent);
     samples[n]=new { Tick=BitConverter.ToUInt32(rows,at), AgentIndex=BitConverter.ToUInt32(rows,at+4),
      AgentClass=agent, Door=door,
      DoorMeshAlignmentSquared=points!=null&&BitConverter.ToUInt32(points,n*1584+1576)!=0?(double?)BitConverter.ToDouble(points,n*1584+1568):null,
      DoorOpenStateKnown=false, BathControl=paths[0], StablesControl=paths[1], BathToStables=paths[2], StablesToBath=paths[3]};
    }
   }
   var hdr=Read(handle,image,0x14563000,88);
   int gradeCount=BitConverter.ToInt32(hdr,60);
   if(gradeCount<0||gradeCount>512)throw new IOException("Grade observation sample bounds");
   var grades=new object[gradeCount];
   if(gradeCount!=0){
    var rows=Read(handle,image,0x14563058,gradeCount*48);
    for(int n=0;n<gradeCount;n++){
     int at=n*48;
     grades[n]=new { CallerRva=BitConverter.ToUInt32(rows,at+24), OriginalGrade=BitConverter.ToInt32(rows,at+28),
      ActualGrade=BitConverter.ToInt32(rows,at+32), CandidateCount=BitConverter.ToInt32(rows,at+36),
      StreamIndex=BitConverter.ToUInt32(rows,at+40)};
    }
   }
   var refresh=Read(handle,image,0x1456239c,12);
   return new { SeamWallNavUpdates=navBuild?0:BitConverter.ToUInt32(refresh,0), SeamWallNavState=navBuild?0:BitConverter.ToUInt32(refresh,4), NavBuildCalls=navBuild?BitConverter.ToUInt32(refresh,0):0, NavBuildConfig=navBuild?BitConverter.ToUInt32(refresh,4):0, NavBuildStatus=navBuild?BitConverter.ToUInt32(refresh,8):0, SampleCount=sampleCount, GroundSupport=geometry&&!doorTransition?ReadGroundSupport3667(handle,image,samples):null, DoorTransition=doorTransition?ReadDoorTransition3670(handle,image,sampleCount):null, GradeCount=gradeCount, Samples=samples, Grades=grades,
    GradeGeneration=BitConverter.ToUInt32(hdr,56), GradeOverflow=BitConverter.ToUInt32(hdr,64),
    GradeUnclassified=BitConverter.ToUInt32(hdr,68), GradeInvalid=BitConverter.ToUInt32(hdr,72),
    GradeOffThread=BitConverter.ToUInt32(hdr,76), GradeUnarmed=BitConverter.ToUInt32(hdr,80)};
  }finally{CloseHandle(handle);}
 }

 static object ReadDoorTransition3670(IntPtr handle,IntPtr image,int count){
  if(count==0)return null;
  var raw=Read(handle,image,0x1456d700,72);
  var openCounts=new int[count];
  for(int i=0;i<count;i++)openCounts[i]=BitConverter.ToInt32(raw,40+i*4);
  return new { DoorIndex=BitConverter.ToUInt32(raw,16), DoorSerial=BitConverter.ToUInt32(raw,20),
   AbilitySystemIndex=BitConverter.ToUInt32(raw,24), AbilitySystemSerial=BitConverter.ToUInt32(raw,28),
   ZeroOpenCountBaselineTick=BitConverter.ToUInt32(raw,32), FirstPositiveOpenCountTick=BitConverter.ToUInt32(raw,36),
   OpenCounts=openCounts };
 }
 static object ReadGroundSupport3667(IntPtr handle,IntPtr image,object[] paths){
  if(paths.Length==0)return null;
  var header=Read(handle,image,0x1456d700,48);
  uint count=BitConverter.ToUInt32(header,0);
  if(count==0)return null;
  if(count!=7)throw new IOException("Ground support row count");
  var rows=Read(handle,image,0x1456d730,7*152);
  Func<byte[],int,double[]> vector=(b,o)=>new[]{BitConverter.ToDouble(b,o),BitConverter.ToDouble(b,o+8),BitConverter.ToDouble(b,o+16)};
  Func<int,string> name=o=>{
   ulong id=BitConverter.ToUInt64(rows,o);
   if(id==0)return null;
   string value;
   return DndRuntimeInputGraphScanner.TryReadNativeFName(handle,unchecked((ulong)image.ToInt64()),id,out value)?value:null;
  };
  var observations=new object[7];
  for(int i=0;i<7;i++){
   int o=i*152;
   bool hit=BitConverter.ToUInt32(rows,o+144)!=0;
   bool projected=BitConverter.ToUInt32(rows,o+148)!=0;
   var start=vector(rows,o);
   var end=vector(rows,o+24);
   var impact=hit?vector(rows,o+48):null;
   observations[i]=new { RayStart=start, RayEnd=end, Hit=impact,
    OwnerClass=name(o+96), Owner=name(o+104), ComponentClass=name(o+112), Component=name(o+120),
    StaticMesh=name(o+128), MeshPackage=name(o+136),
    ProjectionInput=new[]{start[0],start[1],hit?impact[2]+10:start[2]-90},
    Projected=projected?vector(rows,o+72):null };
  }
  return new { TraceTypeQuery=0, CollisionChannel=BitConverter.ToUInt32(header,4), TraceComplex=false,
   IgnoredActors=0, IgnoreSelf=false, WorldGeneration=BitConverter.ToUInt32(header,8),
   AgentIndex=BitConverter.ToUInt32(header,12), NavDataIndex=BitConverter.ToUInt32(header,16),
   NavDataClass="RecastNavMesh", ProjectionExtent=vector(header,24), Observations=observations };
 }
 public static object ReadFixed3661(int pid,long ticks){
  IntPtr image;var handle=TutorialHandle(pid,ticks,false,out image,true);
  try{
   var first=Read(handle,image,0x14562200,0x2A0);
   var second=Read(handle,image,0x14562200,0x2A0);
   if(!first.SequenceEqual(second))throw new IOException("3661 records changed");
   return new { FailureStatus=BitConverter.ToUInt32(second,0),
    Stage=BitConverter.ToUInt32(second,0x100), Generation=BitConverter.ToUInt32(second,0x104),
    WorldRecorded=BitConverter.ToUInt64(second,0x108)!=0,
    ManagerRecorded=BitConverter.ToUInt64(second,0x110)!=0, PreflightReason=BitConverter.ToUInt32(second,0x170), CommitRejectMask=BitConverter.ToUInt32(second,0x174), EarlyGameType=BitConverter.ToUInt32(second,0x178), EarlyGameInfoBits=BitConverter.ToUInt32(second,0x17c), ReadyRejectMask=BitConverter.ToUInt32(second,0x180), StreamsBeforeFlush=BitConverter.ToUInt32(second,0x184), StreamsAfterFlush=BitConverter.ToUInt32(second,0x188), VisibleMask=BitConverter.ToUInt32(second,0x18c), NativeReady=BitConverter.ToUInt32(second,0x190), LocalGeneration=BitConverter.ToUInt32(second,0x194), StartOwnerMask=BitConverter.ToUInt32(second,0x198), SeamWallNavUpdates=BitConverter.ToUInt32(second,0x19c), SeamWallNavState=BitConverter.ToUInt32(second,0x1a0),
    BathActorNumber=BitConverter.ToUInt32(second,0x20c),
    StablesActorNumber=BitConverter.ToUInt32(second,0x210),
    BathResult=BitConverter.ToUInt32(second,0x270),
    StablesResult=BitConverter.ToUInt32(second,0x298),
    QualifiedCopies=BitConverter.ToUInt32(second,0x248)};
  }finally{CloseHandle(handle);}
 }

 public static object ReadFault3660(int pid,long ticks){
  IntPtr image;var handle=TutorialHandle(pid,ticks,false,out image,true);
  try{
   if(Convert.ToHexString(Read(handle,image,0x3980ebd,7))!="E93E9D68119090" ||
      Convert.ToHexString(Read(handle,image,0x3989c7e,5))!="E81D106811")
    throw new IOException("Loaded 3660 fault calls mismatch");
   var first=Read(handle,image,0x14562200,32);
   var second=Read(handle,image,0x14562200,32);
   if(!first.SequenceEqual(second))throw new IOException("3660 fault record changed");
   return new {Status=BitConverter.ToUInt32(second,0),
    WorldContextRecorded=BitConverter.ToUInt64(second,8)!=0,
    WorldRecorded=BitConverter.ToUInt64(second,16)!=0,
    GameStateRecorded=BitConverter.ToUInt64(second,24)!=0};
  }finally{CloseHandle(handle);}
 }

 public static object ReadPortalCopy(int pid,long ticks){
  return ReadPortalScope(pid,ticks,"E814EEFFFF","E8DFBD990E",17916302103165908069UL);
 }
 static object ReadPortalScope(int pid,long ticks,string prepareCall,string copyCall,ulong expectedNonce){
  IntPtr image;var h=TutorialHandle(pid,ticks,false,out image,true);
  try{
   if(Convert.ToHexString(Read(h,image,0x666f9d7,5))!=prepareCall ||
      Convert.ToHexString(Read(h,image,0x666eda0,5))!=copyCall)
    throw new IOException("Loaded portal calls mismatch");
   var first=Read(h,image,0x14562000,0x170);
   var second=Read(h,image,0x14562000,0x170);
   if(!first.SequenceEqual(second))throw new IOException("3656 records changed during observation");
   const int portal=0x100;
   ulong nonce=BitConverter.ToUInt64(second,portal);
   if(nonce!=0 && nonce!=expectedNonce)throw new IOException("Portal nonce mismatch");
   return new {
    Nonce=nonce.ToString(), Status=BitConverter.ToUInt32(second,portal+56),
    Calls=BitConverter.ToUInt32(second,portal+60),
    World=BitConverter.ToUInt64(second,portal+8), Level=BitConverter.ToUInt64(second,portal+16),
    PlacementActor=BitConverter.ToUInt64(second,portal+24),
    ActiveSpawner=BitConverter.ToUInt64(second,portal+32),
    Spawner=BitConverter.ToUInt64(second,portal+40),
    PreloadProps=BitConverter.ToUInt64(second,portal+48),
    BeforeInitializeFlushCount=BitConverter.ToUInt32(second,0),
    AfterInitializeFlushCount=BitConverter.ToUInt32(second,0x80),
    RawRecords=Convert.ToBase64String(second)
   };
  }finally{CloseHandle(h);}
 }

 public static string[] Observe3652(int pid,long ticks,ulong nonce,bool enable){
  IntPtr image;var h=TutorialHandle(pid,ticks,enable,out image,true);
  try{
   if(enable){var old=Read(h,image,0x14561000,72);if(old.Any(x=>x!=0))throw new IOException("Observation record already used");Write(h,image,0x14561008,BitConverter.GetBytes(nonce));Write(h,image,0x14561000,BitConverter.GetBytes(1UL));}
   var b=Read(h,image,0x14561000,72);if(BitConverter.ToUInt64(b,8)!=nonce)throw new IOException("Observation nonce mismatch");
   var result=new System.Collections.Generic.List<string>();result.Add(Convert.ToBase64String(b));
   ulong cls=BitConverter.ToUInt64(b,48);for(int n=0;n<16&&cls!=0;n++){
    try {
     var c=Read(h,new IntPtr(unchecked((long)cls)),0,72);string name;
     if(!DndRuntimeInputGraphScanner.TryReadNativeFName(h,unchecked((ulong)image.ToInt64()),BitConverter.ToUInt64(c,24),out name))throw new IOException("Class name unresolved");
     result.Add(name);
     int depth=BitConverter.ToInt32(c,0x38);
     if(depth<0 || depth>128)throw new IOException("Class depth outside verified bounds");
     if(depth==0)break;
     ulong chain=BitConverter.ToUInt64(c,0x30);
     if(chain<0x10000)throw new IOException("Invalid base-chain array");
     var entries=Read(h,new IntPtr(unchecked((long)chain)),(depth-1)*8,16);
     ulong parent=BitConverter.ToUInt64(entries,0);
     if(parent<0x10030 || BitConverter.ToUInt64(entries,8)!=cls+0x30)throw new IOException("Class base-chain anchor mismatch");
     cls=parent-0x30;
    } catch(IOException error) {
     result.Add("CLASS_READ_ERROR depth="+n+" pointer=0x"+cls.ToString("X")+" "+error.Message);
     break;
    }
   }
   return result.ToArray();
  }finally{CloseHandle(h);}
 }
}







