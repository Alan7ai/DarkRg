// Offline only. Exercise the production row matcher and filter with synthetic
// engine names derived independently from placed actors and native V2 rows.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
using Name = unsigned long long;
using Address = unsigned long long;
#include "ShrineCatalog3745.hpp"
#include "ShrineGroups3745.hpp"
using namespace shrine3745;

struct Fixture { int group; unsigned slot, kind; Name path, actor, loot, monster, props; };
#include "fixtures.inc"

static int current = -1;
static Name seed;
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d group %d seed %llu: %s\n", \
    __LINE__, current, seed, #x); exit(1); } } while (false)

template<class T, unsigned long long N>
constexpr unsigned sizeOf(const T (&)[N]) { return N; }

static Name bind(const char16_t* text) {
    for (unsigned i=0; i<sizeOf(names); ++i) {
        unsigned j=0;
        while (text[j] && text[j]==names[i][j]) ++j;
        if (text[j]==names[i][j]) return i+1;
    }
    return 0;
}

static Refs original(const Fixture& f, Name sentinel=0xffffffffULL) {
    auto ref=[sentinel](Name object, Address allocation) -> Reference {
        // Distinct owned buffers with empty subpaths must survive suppression.
        return {object ? (0xabcULL<<32)|object : sentinel,
                object ? object+10000 : 0, object, allocation, 0, 8};
    };
    return {ref(f.loot,101),ref(f.monster,102),ref(f.props,103)};
}

static void unchanged(Cache& cache, Name path, Name actor, const Refs& before) {
    Refs row=before;
    if (const auto* choice=identify(cache,row)) filter(cache,seed,path,actor,*choice,row);
    CHECK(!memcmp(&row,&before,sizeof row));
}

static void guards() {
    Cache cache{};
    CHECK(!identify(cache,original(cases[0])));
    prepare(cache,bind);
    CHECK(!identify(cache,Refs{}));
    unsigned expectedKinds[sizeOf(choices)]={};
    for (const auto& f:cases) {
        current=f.group;
        const auto row=original(f);
        if (current<0) {
            unchanged(cache,f.path,f.actor,row);
            unchanged(cache,f.path,f.actor,original(f,0));
            continue;
        }
        const auto* choice=identify(cache,row);
        CHECK(choice);
        const auto& group=groups[current];
        const auto& point=points[group.first+f.slot];
        CHECK(point.kind==f.kind && point.kind<32);
        expectedKinds[choice-choices]|=1u<<f.kind;
        CHECK(choice->kinds & (1u<<point.kind));
        CHECK(choice->monster==bool(f.monster));
        CHECK((choice->asset==255)==(!f.monster && !f.props));
        CHECK((choice->loot==255)==!f.loot);
        CHECK(cache.paths[group.path]==f.path);
        CHECK((cache.actors[point.actor] | (Name(point.number)<<32))==f.actor);
        auto bad=row;
        auto& active=f.monster ? bad.monster : f.props ? bad.props : bad.loot;
        auto& unused=f.monster ? bad.props : bad.monster;
        active.package=0; CHECK(!identify(cache,bad));
        bad=row; active.object=0; CHECK(!identify(cache,bad));
        bad=row; active.length=1; CHECK(!identify(cache,bad));
        bad=row; unused.weak=1ULL<<32; CHECK(!identify(cache,bad));
        bad=row; unused.object=active.object; CHECK(!identify(cache,bad));
        bad=row; unused.package=active.package; CHECK(!identify(cache,bad));
        bad=row; unused.length=1; CHECK(!identify(cache,bad));
        if (choice->asset==255) {
            bad=row; bad.props.weak=1ULL<<32; CHECK(!identify(cache,bad));
            bad=row; bad.props.object=active.object; CHECK(!identify(cache,bad));
            bad=row; bad.props.package=active.package; CHECK(!identify(cache,bad));
            bad=row; bad.props.length=1; CHECK(!identify(cache,bad));
        }
        bad=row; bad.loot.length=1; CHECK(!identify(cache,bad));
        bad=row; bad.loot.object=999999; CHECK(!identify(cache,bad));
        bad=row; bad.loot.package=f.loot ? 0 : 777; CHECK(!identify(cache,bad));
        bad=row; bad.loot.weak=1ULL<<32;
        if (!f.loot) CHECK(!identify(cache,bad));
        bad=row; active.weak=0; CHECK(identify(cache,bad)==choice);
        Cache partial=cache;
        partial.version=0; CHECK(!identify(partial,row));
        if (choice->asset!=255) {
            partial=cache; partial.objects[choice->asset]=0; CHECK(!identify(partial,row));
        }
        if (f.loot) {
            partial=cache; partial.objects[choice->loot]=0; CHECK(!identify(partial,row));
        }
        partial=cache; partial.actors[point.actor]=0;
        unchanged(partial,f.path,f.actor,row);
        partial=cache; partial.paths[group.path]=0;
        unchanged(partial,f.path,f.actor,row);
        unchanged(cache,0,f.actor,row);
        unchanged(cache,999999,f.actor,row);
        unchanged(cache,f.path,0,row);
        unchanged(cache,f.path,f.actor^(1ULL<<55),row);
        unchanged(cache,f.path,f.actor^0x40000000ULL,row);
    }
    // Every distinct V2 signature must accept exactly its own generator kinds.
    // Two ornate chest signatures occur in three generators and one mimic in two.
    unsigned shared=0;
    for (unsigned i=0;i<sizeOf(choices);++i) {
        const unsigned mask=expectedKinds[i];
        CHECK(mask && choices[i].kinds==mask);
        if (mask & (mask-1)) ++shared;
    }
    CHECK(shared==3);
    for (const auto& note:cache.notes)
        CHECK(!note.seen && !note.kept && !note.skipped && !note.unexpected);
    // A known but incorrect resource at a real marker must be reported only.
    for (const auto& f:cases) if (f.group>=0) {
        current=f.group;
        Fixture mismatch{};
        mismatch.props=bind(f.props==bind(u"Id_Props_Statue01")
                            ? u"Id_Props_Statue02" : u"Id_Props_Statue01");
        const auto other=original(mismatch);
        unchanged(cache,f.path,f.actor,other);
    }
    for (unsigned i=0; i<sizeOf(groups); ++i) {
        const auto& note=cache.notes[i];
        CHECK(!note.seen && !note.kept && !note.skipped);
        CHECK(note.unexpected==(1u<<groups[i].count)-1);
    }
}

static unsigned coverage[sizeOf(cases)];
static unsigned runOrder(Cache& cache, bool reverse) {
    unsigned mask[sizeOf(groups)]={};
    for (unsigned k=0; k<sizeOf(cases); ++k) {
        unsigned n=reverse ? sizeOf(cases)-1-k : k;
        const auto& f=cases[n];
        current=f.group;
        if (current<0) continue;
        const Name sentinel=reverse ? 0 : 0xffffffffULL;
        auto expected=original(f,sentinel);
        Refs row=expected;
        const auto* choice=identify(cache,row);
        CHECK(choice);
        filter(cache,seed,f.path,f.actor,*choice,row);
        bool kept=!memcmp(&row,&expected,sizeof row);
        CHECK(kept==(f.slot==pick(seed,current,groups[current].count)));
        coverage[n]|=kept ? 1u : 2u;
        if (kept) {
            mask[current]|=1u<<f.slot;
        } else {
            Reference* refs[]={&expected.loot,&expected.monster,&expected.props};
            for (auto* ref : refs) {
                ref->weak=sentinel;
                ref->package=ref->object=0;
            }
            CHECK(!memcmp(&row,&expected,sizeof row));
            CHECK(!identify(cache,row));
        }
    }
    unsigned count=0;
    for (unsigned i=0; i<sizeOf(groups); ++i) {
        current=int(i);
        auto all=(1u<<groups[i].count)-1;
        const auto& note=cache.notes[i];
        CHECK(mask[i] && !(mask[i]&(mask[i]-1)));
        CHECK(note.seen==all && note.kept==mask[i] && note.skipped==(all^mask[i]));
        CHECK(!note.unexpected);
        CHECK(mask[i]==(1u<<pick(seed,i,groups[i].count)));
        ++count;
    }
    return count;
}

int main() {
    static_assert(sizeOf(groups)==46 && sizeOf(points)==107 && sizeOf(choices)==33);
    guards();
    Cache cache{};
    for (unsigned i=0; i<256; ++i) {
        seed=i==255 ? ~Name(0) : i;
        prepare(cache,bind);
        CHECK(runOrder(cache,false)==sizeOf(groups));
        if (i==255) {
            printf("OBS ");
            for(const auto& m : cache.notes)
                printf("%02x%02x%02x%02x",m.seen,m.kept,m.skipped,m.unexpected);
            printf("\n");
        }
        Cache initial=cache;
        runOrder(cache,true);
        CHECK(!memcmp(&cache,&initial,sizeof cache));
        prepare(cache,bind);
        runOrder(cache,true);
        CHECK(!memcmp(&cache,&initial,sizeof cache));
    }
    unsigned props=0,chests=0,mimics=0,untouched=0,loose=0,hoards=0,monsters=0;
    for (unsigned n=0; n<sizeOf(cases); ++n) {
        const auto& f=cases[n];
        if (f.group<0) { ++untouched; continue; }
        CHECK(coverage[n]==3);
        if (f.monster) {
            if (f.loot==bind(u"Id_LootDropGroup_MimicLarge") ||
                f.loot==bind(u"Id_LootDropGroup_MimicMedium") ||
                f.loot==bind(u"Id_LootDropGroup_MimicUnique")) ++mimics;
            else ++monsters;
        }
        else if (!f.props) ++loose;
        else if (f.props==bind(u"Id_Props_Hoard01_6")) ++hoards;
        else if (f.loot) ++chests;
        else ++props;
    }
    CHECK(props==92 && chests==46 && mimics==37 && monsters==16 && loose==2 && hoards==1);
    constexpr unsigned draws=120000;
    unsigned worst=0;
    for (unsigned i=0; i<sizeOf(groups); ++i) {
        current=int(i);
        const unsigned count=groups[i].count;
        unsigned hits[4]={};
        for (seed=0; seed<draws; ++seed) {
            unsigned j=pick(seed,i,count);
            CHECK(j<count);
            ++hits[j];
        }
        const unsigned expected=draws/count;
        for (unsigned j=0; j<count; ++j) {
            unsigned delta=hits[j]>expected ? hits[j]-expected : expected-hits[j];
            if (delta>worst) worst=delta;
            // Six binomial standard deviations per candidate, deterministic seeds.
            CHECK(1ULL*delta*delta*count<=36ULL*expected*(count-1));
        }
    }
    printf("PASS 46 groups, 107 markers, 256 seeds with reloads; %u shrines, "
           "%u chest, %u mimic, %u fake-death, %u loose loot, %u hoard, %u non-target rows; "
           "%u draws/group, max absolute deviation %u/%u.\n",
           props,chests,mimics,monsters,loose,hoards,untouched,draws,worst,draws);
}
