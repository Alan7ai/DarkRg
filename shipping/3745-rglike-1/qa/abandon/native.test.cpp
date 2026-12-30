#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <string_view>

namespace portal_round {
using Address=std::uint64_t;
template<class T> T Read(Address base,unsigned offset);
}
#include "map-ui-3701-round.hpp"

using namespace dnd_round3701;
namespace {
constexpr Address recordsRva=0x1452c000, oldWorld=13, travelWorld=14;
constexpr unsigned sourceBytes=64+608+0x9000;
constexpr Key oldKey{123,3,7,8}, nextKey{123,4,9,10};
struct File {
    const void* data{};
    unsigned size{}, reads{};
};
File sourceFile, deathFile, abandonFile;
RoundRecords3744 records;

void* open(const char16_t* path,unsigned,unsigned,void*,unsigned,unsigned,void*) {
    const std::u16string_view file(path);
    File* result=nullptr;
    if(file==u"T:/rounds/native-current-input.bin") result=&sourceFile;
    if(file==u"T:/rounds/death-ready.bin") result=&deathFile;
    if(file==u"T:/rounds/abandon-ready.bin") result=&abandonFile;
    if(!result) return reinterpret_cast<void*>(~Address(0));
    ++result->reads;
    return result->data ? result : reinterpret_cast<void*>(~Address(0));
}
int size(void* handle,long long* length) {
    *length=static_cast<File*>(handle)->size;
    return 1;
}
int read(void* handle,void* output,unsigned bytes,unsigned* copied,void*) {
    std::memcpy(output,static_cast<File*>(handle)->data,bytes);
    *copied=bytes;
    return 1;
}
int close(void*) { return 1; }
}

template<class T> T portal_round::Read(Address base,unsigned offset) {
    const auto address=base+offset;
    const auto image=reinterpret_cast<Address>(&records)-recordsRva;
    switch(address-image) {
        case 0xf697400: return static_cast<T>(reinterpret_cast<Address>(&open));
        case 0xf697438: return static_cast<T>(reinterpret_cast<Address>(&size));
        case 0xf6973c0: return static_cast<T>(reinterpret_cast<Address>(&read));
        case 0xf697488: return static_cast<T>(reinterpret_cast<Address>(&close));
    }
    assert(address-reinterpret_cast<Address>(&records) <= sizeof(records)-sizeof(T));
    T value;
    std::memcpy(&value,reinterpret_cast<const void*>(address),sizeof(value));
    return value;
}

int main() {
    constexpr char16_t sourcePath[]=u"T:/rounds/native-current-input.bin";
    const auto image=reinterpret_cast<Address>(&records)-recordsRva;
    auto& route=records.route;
    route.enabled=1;
    route.nonce=oldKey.nonce;
    route.pathUnits=sizeof(sourcePath)/sizeof(sourcePath[0]);
    std::memcpy(route.path,sourcePath,sizeof(sourcePath));

    const NativeSource nextSource{0x31303533444e444cULL,nextKey.nonce,sourceBytes,3053,
                                  nextKey.generation,72,73,nextKey.matchLow,nextKey.matchHigh};
    auto published=nextSource;
    sourceFile={&published,sourceBytes};
    RoundEndReceipt3745 quit{{'D','N','D','Q','U','I','T','1'},oldKey};
    DeathReceipt3744 death{{'D','N','D','D','E','A','D','1'},oldKey};
    auto permit=[&] { return ReadRoundEnd3745(image,oldKey); };

    assert(!permit());
    abandonFile={&quit,sizeof(quit)};
    assert(permit());
    abandonFile.size--;
    assert(!permit());
    abandonFile.size+=2;
    assert(!permit());
    abandonFile={&death,sizeof(death)};
    deathFile={&quit,sizeof(quit)};
    assert(!permit());
    deathFile={&death,sizeof(death)};
    assert(permit() && abandonFile.reads==1);
    deathFile={};
    abandonFile={&quit,sizeof(quit)};
    for(const Key key : {Key{124,3,7,8}, Key{123,4,7,8}, Key{123,3,9,8}, Key{123,3,7,9}}) {
        quit.previous=key;
        assert(!permit());
    }
    quit.previous=oldKey;
    published.matchLow=oldKey.matchLow;
    published.matchHigh=oldKey.matchHigh;
    assert(!permit());
    published=nextSource;
    published.generation=oldKey.generation;
    assert(!permit());
    published=nextSource;
    published.nonce++;
    assert(!permit());
    published=nextSource;
    assert(permit());

    auto& input=records.input;
    auto& captures=records.captures;
    input.enabled=input.attempts=input.setter=1;
    input.status=6;
    input.nonce=captures.nonce=oldKey.nonce;
    input.revision=route.consumed=oldKey.generation;
    route.status=100;
    route.matchLow=oldKey.matchLow;
    route.matchHigh=oldKey.matchHigh;
    captures.magic=0x31333033564e4954ULL;
    captures.entry.sequence=2;
    captures.entry.status=100;
    captures.entry.world=oldWorld;
    records.selectedAndPadding[4]=7;

    assert(!RetireRoundEnd3745(records,oldKey,nextKey,oldWorld,oldWorld));
    assert(!RetireRoundEnd3745(records,oldKey,nextKey,oldWorld-1,travelWorld));
    auto retire=[&] { return RetireRoundEnd3745(records,oldKey,nextKey,oldWorld,travelWorld); };
    route.matchHigh++;
    assert(!retire());
    route.matchHigh=oldKey.matchHigh;
    captures.nonce++;
    assert(!retire());
    captures.nonce=oldKey.nonce;
    captures.entry.sequence=3;
    assert(!retire());
    captures.entry.sequence=2;
    captures.final.sequence=2;
    captures.final.status=100;
    captures.final.world=oldWorld;
    assert(OldRoundExtracted(image,oldKey,oldWorld));
    assert(!retire());
    captures.final.sequence=captures.final.status=0;
    assert(retire());
    assert(!retire());
    assert(route.enabled && route.path[0]==u'J' && input.enabled && records.selectedAndPadding[4]==7);
    assert(!input.attempts && !route.consumed && !captures.entry.status && !captures.final.status);
    std::puts("3745 native abandon receipt and round retirement checks passed");
}
