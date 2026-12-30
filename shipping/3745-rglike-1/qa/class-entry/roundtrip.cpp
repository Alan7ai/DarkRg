// Offline test only. Memory ownership for the three newly supplied arrays is
// modeled here. This executable has no game or player database dependencies.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define check_input(x) do {if(!(x)){fprintf(stderr,"Failed at %d: %s\n",__LINE__,#x);exit(1);}} while(0)
#define assert(x) check_input(x)
#define LOCAL_PREPARATION_TEST
#include "ClassPreparations3745.cpp"
using namespace local_preparations;
static int allocations, frees;
static RoleArray1020& group(RoleAccount730& a,unsigned k) {
    return *reinterpret_cast<RoleArray1020*>(a.bytes+0x118+16*k);
}
static RoleString730 str(const char16_t* s) {
    int n=1;
    while(s[n-1]) ++n;
    return {reinterpret_cast<const unsigned short*>(s),n,n};
}
static RoleArray1020 duplicate(RoleArray1020 source) {
    if (!source.count) return {};
    auto rows=static_cast<Choice*>(calloc(source.count,sizeof(Choice)));
    assert(rows); ++allocations;
    for(int i=0;i<source.count;++i) {
        rows[i]=reinterpret_cast<const Choice*>(source.data)[i];
        auto& id=rows[i].name;
        auto x=static_cast<unsigned short*>(malloc(id.count*2));
        assert(x); ++allocations;
        memcpy(x,id.data,id.count*2);
        id.data=x;
        id.capacity=id.count;
    }
    return {reinterpret_cast<unsigned char*>(rows),source.count,source.count};
}
static void release(RoleArray1020& a) {
    if (a.data) {
        for(int i=0;i<a.count;++i) {
            free((void*)reinterpret_cast<const Choice*>(a.data)[i].name.data);
            ++frees;
        }
        free((void*)a.data);
        ++frees;
    }
    a={};
}
static void cloneAccount(void* out,const void* in) {
    auto a=static_cast<RoleAccount730*>(out);
    memcpy(out,in,sizeof(*a));
    for(unsigned k=0;k<3;++k) group(*a,k)=duplicate(group(*a,k));
}
static void drop(void* in) {
    for(unsigned k=0;k<3;++k) release(group(*static_cast<RoleAccount730*>(in),k));
}
static void badCopy(void* out,const void* in) {
    cloneAccount(out,in);
    auto& a=group(*static_cast<RoleAccount730*>(out),2);
    if (a.count) ++const_cast<Choice*>(reinterpret_cast<const Choice*>(a.data))[0].sequence;
}
static void check(const unsigned char* data,int sample) {
    const auto loadout=data+64+608;
    const auto& book=*reinterpret_cast<const Book*>(loadout+tail);
    auto roleId = *reinterpret_cast<const unsigned*>(data+64+68+12);
    RoleProfile730 profile{str(u"local"),str(u"Player"),str(u"character"),
        {reinterpret_cast<const unsigned short*>(data+64+84+3*130),int(roleId),65},1};
    const unsigned mask=maskFor(profile.design);
    const unsigned expected[]={2,0,1,0,5,1,1,0,1,0,1,5};
    assert(mask==expected[sample]);
    if(!mask) {
        assert(book.magic==0);
        if(sample==7) assert(loadout[0x38]==2);
        return;
    }
    Lists lists;
    assert(unpack(book,mask,lists));
    Book malformed=book;
    malformed.version=2;
    Lists ignored;
    assert(!unpack(malformed,mask,ignored));
    malformed=book;
    malformed.counts[0]=17;
    assert(!unpack(malformed,mask,ignored));
    if(book.counts[0]>1) {
        malformed=book;
        malformed.rows[1].slot=malformed.rows[0].slot;
        assert(!unpack(malformed,mask,ignored));
        malformed=book;
        malformed.rows[0].units=66;
        assert(!unpack(malformed,mask,ignored));
    }
    RoleAccount730 generated{};
    RoleField730(&generated,0)=profile.account;
    RoleField730(&generated,0xa8)=str(u"DesignDataPlayerCharacter:Id_PlayerCharacter_Fighter");
    generated.bytes[0x80]=0x7b;
    RoleLoadout1020 inventory{{},{},{},loadout[0x38]};
    TutorialAccountCopyApi2787 api{cloneAccount,drop};
    auto result=PrepareTutorialAccount2787(true,true,&generated,&profile,&inventory,&api,lists.groups,mask);
    assert(result==TutorialAccountResult2787::Prepared);
    assert(RoleEqual730(RoleField730(&generated,0xa8),profile.design));
    assert(generated.bytes[0x80]==0x7b);
    alignas(8) unsigned char record[0x300]{};
    RoleArray1020 *dest[3]{reinterpret_cast<RoleArray1020*>(record+0x290),
        reinterpret_cast<RoleArray1020*>(record+0x2b0),reinterpret_cast<RoleArray1020*>(record+0x2a0)};
    const unsigned char* prior[3];
    Choice seed{0,0,str(u"old")};
    for(unsigned k=0;k<3;++k) {
        *dest[k]=duplicate({reinterpret_cast<unsigned char*>(&seed),1,1});
        prior[k]=dest[k]->data;
        assert(sameRows(group(generated,k),lists.groups[k]));
    }
    if (sample==4) {
        assert(!transfer(generated,record,mask,lists,{badCopy,drop}));
        for(unsigned k=0;k<3;++k) assert(dest[k]->data==prior[k]);
    }
    assert(transfer(generated,record,mask,lists,api));
    for(unsigned k=0;k<3;++k) if (mask&(1u<<k)) {
        assert(sameRows(*dest[k],lists.groups[k]));
        if(dest[k]->count) assert(dest[k]->data!=group(generated,k).data);
    } else assert(dest[k]->data==prior[k]);
    drop(&generated);
    for(unsigned k=0;k<3;++k) {
        if(mask&(1u<<k)) assert(sameRows(*dest[k],lists.groups[k]));
        release(*dest[k]);
    }
    assert(allocations==frees);
}
int main(int argc,char** argv) {
    assert(argc==2);
    FILE* input=fopen(argv[1],"rb");
    assert(input);
    alignas(8) static unsigned char data[64+608+0x9000];
    for(int i=0;i<12;++i) {
        assert(fread(data,1,sizeof(data),input)==sizeof(data));
        check(data,i);
    }
    assert(fgetc(input)==EOF && allocations==frees && allocations>0);
    fclose(input);
    printf("{\"records\":12,\"classes\":10,\"allocations\":%d,\"frees\":%d,"
        "\"failedCopyAtomic\":true,\"gameLaunched\":false}\n",allocations,frees);
    return 0;
}
