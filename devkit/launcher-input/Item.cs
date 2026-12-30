#nullable disable
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

// Decode the native OWNED ItemData copies, not gameplay objects. The caller
// supplies the existing bounded read/FName resolver after owned-process checks.
// Any field/array/name failure throws; never return a partial inventory.
public static class TutorialItemDecoder3033 {
 static string Asset(byte[] data,int at,Func<ulong,string> name,bool empty=false){
  string type=name(BitConverter.ToUInt64(data,at)),id=name(BitConverter.ToUInt64(data,at+8));
  if(empty&&type=="None"&&id=="None")return null;
  if(String.IsNullOrEmpty(type)||String.IsNullOrEmpty(id)||type=="None"||id=="None"||type.IndexOf(':')>=0||id.IndexOf(':')>=0)throw new InvalidOperationException("Incomplete native primary asset ID");
  return type+":"+id;
 }
 static byte[] Array(byte[] data,int at,int stride,int limit,Func<ulong,int,byte[]> read){
  ulong p=BitConverter.ToUInt64(data,at);int n=BitConverter.ToInt32(data,at+8),cap=BitConverter.ToInt32(data,at+12);
  if(n<0||n>limit||cap<n||cap>4096||(n>0&&p<0x10000))throw new InvalidOperationException("Native array bounds or incomplete read");
  if(n==0)return new byte[0];byte[] bytes=read(p,checked(n*stride));if(bytes==null||bytes.Length!=n*stride)throw new InvalidOperationException("Native array read failed");return bytes;
 }
 static string Text(byte[] data,int at,Func<ulong,int,byte[]> read){
  int n=BitConverter.ToInt32(data,at+8),cap=BitConverter.ToInt32(data,at+12);ulong p=BitConverter.ToUInt64(data,at);
  if(n==0&&cap>=0&&cap<=4096)return "";
  if(n<1||n>257||cap<n||cap>4096||p<0x10000)throw new InvalidOperationException("Native nickname bounds");
  byte[] bytes=read(p,n*2);if(bytes==null||bytes.Length!=n*2||bytes[bytes.Length-1]!=0||bytes[bytes.Length-2]!=0)throw new InvalidOperationException("Native nickname incomplete");
  return new UnicodeEncoding(false,false,true).GetString(bytes,0,bytes.Length-2);
 }
 public static Dictionary<string,object> Item(byte[] row,Func<ulong,int,byte[]> read,Func<ulong,string> name){
  if(row==null||row.Length!=0x200||read==null||name==null)throw new ArgumentException("Complete native inventory row required");
  ulong uid=BitConverter.ToUInt64(row,0);uint inventory=BitConverter.ToUInt32(row,8),slot=BitConverter.ToUInt32(row,12);
  var data=new byte[0x1f0];Buffer.BlockCopy(row,16,data,0,data.Length);
  if(uid==0||uid!=BitConverter.ToUInt64(data,0)||!(inventory==2||inventory==3)||BitConverter.ToUInt32(data,0x20)==0)throw new InvalidOperationException("Native item identity/count mismatch");
  if(inventory==2?slot>=50:slot<1||slot>23)throw new InvalidOperationException("Native slot out of bounds");
  if(data[0x1d8]>1)throw new InvalidOperationException("Native trade bool layout mismatch");
  // Soul-heart account/party metadata has no field in this version's SItem.
  // Keep the save intact instead of silently dropping this special payload.
  if(BitConverter.ToInt32(data,0x38)!=0||BitConverter.ToInt32(data,0x48)!=0)throw new InvalidOperationException("Soul-heart metadata requires a separate verified persistence contract");
  var primary=new List<object>();var secondary=new List<object>();var enchants=new List<object>();
  for(int kind=0;kind<2;kind++){
   byte[] props=Array(data,kind==0?0x118:0x128,0x24,128,read);
   for(int i=0;i<props.Length/0x24;i++){
    int at=i*0x24;var property=new Dictionary<string,object>{{"propertyTypeId",Asset(props,at,name)},{"propertyValue",BitConverter.ToInt32(props,at+0x10)}};
    (kind==0?primary:secondary).Add(property);
    string source=Asset(props,at+0x14,name,true);
    if(source!=null){if(kind==0)throw new InvalidOperationException("Primary enchant source is not representable by SItem secondaryEnchantArray");enchants.Add(new Dictionary<string,object>{{"propertyIndex",i},{"materialItemId",source}});}
   }
  }
  var permitted=new List<object>();foreach(byte area in Array(data,0x1e0,1,64,read))permitted.Add(new Dictionary<string,object>{{"type",(int)area}});
  string id=uid.ToString(CultureInfo.InvariantCulture);
  var payload=new Dictionary<string,object>{{"itemUniqueId",id},{"itemId",Asset(data,8,name)},{"itemCount",BitConverter.ToUInt32(data,0x20)},
   {"inventoryId",inventory},{"slotId",slot},{"itemAmmoCount",BitConverter.ToUInt32(data,0x24)},{"itemContentsCount",BitConverter.ToUInt32(data,0x28)},
   {"primaryPropertyArray",primary},{"secondaryPropertyArray",secondary},{"lootState",(int)data[0x2d]},{"originType",(int)data[0x138]},
   {"originNickName",Text(data,0x140,read)},{"originSteamingModeNickName",Text(data,0x150,read)},{"secondaryEnchantArray",enchants},
   {"tradable",(int)data[0x1d8]},{"permittedAreaArray",permitted}};
  return new Dictionary<string,object>{{"id",id},{"slot",inventory==2?-(checked((int)slot)+1):(int)slot},{"payload",payload}};
 }
}
