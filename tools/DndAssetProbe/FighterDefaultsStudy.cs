using System.Text.RegularExpressions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Assets.Objects.Unversioned;

static class FighterDefaultsStudy {
 public static (int Index,bool Nonzero)[] H(FByteArchive a){var h=new FUnversionedHeader(a);var r=new List<(int,bool)>();if(h.HasValues){var i=new FIterator(h);do{r.Add(i.Current);}while(i.MoveNext());}return r.ToArray();}
 public static string N(FByteArchive a,string[] ns){uint i=a.Read<uint>(),n=a.Read<uint>();if(i>=ns.Length||n>100000)throw new InvalidDataException("FName out of range");return ns[i]+(n==0?"":"_"+(n-1));}
 public static string Id(FByteArchive a,string[] ns){var h=H(a);if(!h.SequenceEqual(new[]{(0,true),(1,true)}))throw new InvalidDataException("PrimaryAssetId header");var t=H(a);if(!t.SequenceEqual(new[]{(0,true)}))throw new InvalidDataException("PrimaryAssetType header");return N(a,ns)+":"+N(a,ns);}
 public static string Tag(FByteArchive a,string[] ns){var h=H(a);if(!h.SequenceEqual(new[]{(0,true)}))throw new InvalidDataException("GameplayTag header");return N(a,ns);}
 public static object Text(FByteArchive a){uint flags=a.Read<uint>();byte history=a.Read<byte>();if(history!=0)throw new InvalidDataException("Only observed Base FText history supported: "+history);return new{flags,history,ns=a.ReadFString(),key=a.ReadFString(),source=a.ReadFString()};}
 public static int Run(){var text=File.ReadAllText((Environment.GetEnvironmentVariable("DND_FIGHTER_FIXTURE") ?? throw new FileNotFoundException("Set DND_FIGHTER_FIXTURE to a local study input.")));var data=Convert.FromHexString(Regex.Match(text,@"UNMAPPED_PAYLOAD bytes=1096 first128Hex=([0-9A-F]+)").Groups[1].Value);var n=text[text.IndexOf("PACKAGE_PROPERTY NameMap:")..];n=n[(n.IndexOf("\n[")+1)..];n=n[..n.IndexOf("\nPACKAGE_PROPERTY")];var names=JArray.Parse(n).Select(x=>(string)x["Name"]!).ToArray();
  var result=Decode(data,names);Console.WriteLine(result.ToString(Formatting.Indented));return result["status"]?.ToString()=="partial_failed"?2:0;
 }
 public static JObject Decode(byte[] data,string[] names){
  string[] fields={"Name","Dialog","FlavorText","ClassInfo","CharacterTypes","ArtData","SoundData","CanUse","IsDefault","IsExperimental","BaseItems","Skills","Spells","Musics","ShapeShifts","Emotes","Abilities","Effects","Perks","DefaultHands"};using var a=new FByteArchive("fixed Fighter native defaults",data);var rows=new List<object>();try{var header=H(a);foreach(var f in header){if(f.Index>=fields.Length)throw new InvalidDataException("Unexpected field "+f.Index);long start=a.Position;object? value=null;if(!f.Nonzero)value="zero_header";else if(f.Index==0||f.Index==2)value=Text(a);else if(new[]{1,3,5,6}.Contains(f.Index))value=Id(a,names);else if(new[]{7,8,9}.Contains(f.Index))value=a.Read<byte>();else {int count=a.Read<int>();if(count<0||count>64)throw new InvalidDataException("Count out of bound");var values=new List<string>();for(int i=0;i<count;i++)values.Add(f.Index==4?Tag(a,names):f.Index==19?N(a,names):Id(a,names));value=values;}rows.Add(new{index=f.Index,name=fields[f.Index],nonzero=f.Nonzero,start,end=a.Position,value});}return JObject.FromObject(new{classification="structural inference using native descriptor sequence; not global schema proof",header,rows,end=a.Position,remaining=a.Length-a.Position,trailing=Convert.ToHexString(data[(int)a.Position..])});}catch(Exception e){return JObject.FromObject(new{status="partial_failed",rows,offset=a.Position,error=e.Message});}
 }
}
