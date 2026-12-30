// Called only for a local copy of a native generator row, before the native
// item, monster and prop loaders resolve it. Never edit the resource table.
namespace shrine3745 {
struct Reference {
    Name weak, package, object;
    Address text;
    int length, capacity;
};
struct Refs {Reference loot, monster, props;};
static_assert(sizeof(Reference)==0x28 && sizeof(Refs)==0x78);

static bool blank(const Reference& r) {
    return !r.package && !r.object && !(r.weak >> 32) && !r.length;
}
static void clearPath(Reference& r, const Reference& empty) {
    // Reuse the native null weak handle, retaining the owned empty subpath.
    r.weak=empty.weak;
    r.package=r.object=0;
}

// Deterministic per game and group. No reroll on a different load order,
// late initialization, or a return to the same room. Reject the uneven tail.
static unsigned pick(Name seed, unsigned group, unsigned count) {
    Name n=seed ^ (0xd6e8feb86659fd93ULL * (group+1));
    const Name limit=(Name(0)-Name(count)) % count;
    for (;;) {
        Name x=(n+=0x9e3779b97f4a7c15ULL);
        x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
        x=(x^(x>>27))*0x94d049bb133111ebULL;
        x^=x>>31;
        if (x>=limit) return unsigned(x%count);
    }
}

static const Choice* identify(const Cache& cache, const Refs& r) {
    if (cache.version!=0x36524853 || r.loot.length) return nullptr;
    const bool asMonster=r.monster.object!=0;
    const auto& resource=asMonster ? r.monster : r.props;
    if (!blank(asMonster ? r.props : r.monster)) return nullptr;
    // A loose trinket is a candidate of its own. Both other references
    // must be truly empty before accepting a loot-only signature.
    const bool lootOnly=!resource.object;
    if (lootOnly ? (!blank(resource) || !r.loot.object) :
                   (!resource.package || resource.length)) return nullptr;
    for (const auto& choice:choices) {
        if (choice.monster!=asMonster || (choice.asset==255)!=lootOnly) continue;
        if (!lootOnly && resource.object!=cache.objects[choice.asset]) continue;
        if (choice.loot==255 ? blank(r.loot) :
            (r.loot.package && r.loot.object && r.loot.object==cache.objects[choice.loot])) return &choice;
    }
    return nullptr;
}

static void filter(Cache& cache, Name seed, Name package, Name actor, const Choice& choice, Refs& r) {
    for (unsigned i=0; i<sizeof(groups)/sizeof(groups[0]); ++i) {
        const auto& group=groups[i];
        if (!package || cache.paths[group.path]!=package) continue;
        for (unsigned j=0; j<group.count; ++j) {
            const auto& point=points[group.first+j];
            const auto base=cache.actors[point.actor];
            if (!base || actor!=(base | (Name(point.number)<<32))) continue;
            auto& note=cache.notes[i];
            const auto bit=static_cast<unsigned char>(1u<<j);
            if (!(choice.kinds & (1u<<point.kind))) {note.unexpected|=bit; return;}
            note.seen|=bit;
            if (pick(seed,i,group.count)==j) {note.kept|=bit; return;}
            // A selected chest keeps its own original roll, including mimics.
            // An unselected chest must leave neither a prop nor loose loot.
            const auto& empty=choice.monster ? r.props : r.monster;
            if (choice.asset!=255) clearPath(choice.monster ? r.monster : r.props,empty);
            if (choice.loot!=255) clearPath(r.loot,empty);
            note.skipped|=bit;
            return;
        }
    }
}
}
