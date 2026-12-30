// Model the two calls from BP_HoardBase. Supply observations, never run the client.
#define DND_HOARD_TEST
#include "../../framework/native/HoardStartup3745.cpp"
#include <initializer_list>
#include <cstdio>
#include <cstdlib>

// The optimized Zig test build defines NDEBUG. Always evaluate test calls.
#define CHECK(expr) do { if (!(expr)) { \
    std::fprintf(stderr,"line %d: %s\n", __LINE__, #expr); std::exit(1); \
} } while (0)

using namespace hoard3745;
struct World {
    mutable Trace telemetry{};
    bool game = true, live = true;
    Address generatedClass = 20, package = 30, current = 40, context = 40;
    Word classKey = 222, packageKey = 333, number = 2147344268ULL;
    unsigned flags = Beginning | 1, layer = 2;
    mutable unsigned worldChecks = 0;
    bool gameThread() const { return game; }
    bool active() const { return live && current; }
    Word expectedClass() const { return classKey; }
    Word expectedPackage() const { return packageKey; }
    Word name(Address obj) const {
        if (obj == 20) return 222;
        if (obj == 30) return 333;
        if (obj == 10) return (number << 32) | 111;
        return 101;
    }
    Address type(Address obj) const { return obj == 10 ? generatedClass : 0; }
    Address outer(Address cls) const { CHECK(cls == 20); return package; }
    Address owner(Address target) const { return target == 50 ? 10 : 0; }
    unsigned beginPlay(Address actor) const { CHECK(actor == 10); return flags; }
    Address world(Address actor) const { CHECK(actor == 10); ++worldChecks; return context; }
    Address localWorld() const { return current; }
    unsigned floor() const { return layer; }
    Trace& trace() const { return telemetry; }
    unsigned count(int slot) const { return (telemetry.counts >> (slot*8)) & 255; }
};

static void reject(World w) {
    CHECK(!startup(w,10,false));
    CHECK(startup(w,10,true));
    for (const int raw : {-1,0,1,3,6,9,200}) CHECK(observe(w,50,raw)==raw);
    CHECK(!w.trace().counts && !w.trace().last);
}

static void gates() {
    World w;
    CHECK(!startup(w,0,false) && !startup(w,11,false));
    CHECK(observe(w,0,6)==6 && observe(w,51,3)==3);
    CHECK(startup(w,10,true) && !w.trace().counts && !w.worldChecks);
    w.game=false; reject(w);
    w=World{}; w.live=false; reject(w);
    w=World{}; w.context=41; reject(w);
    w=World{}; w.current=0; reject(w);
    w=World{}; w.classKey=0; reject(w);
    w=World{}; w.packageKey=0; reject(w);
    w=World{}; w.packageKey=332; reject(w);
    w=World{}; w.generatedClass=0; reject(w);
    w=World{}; w.generatedClass=202; reject(w);
    w=World{}; w.package=31; reject(w);
    w=World{}; w.flags=0; reject(w);
    w=World{}; w.flags=0x18; reject(w);
    w=World{};
    for (int k=0;k<300;++k) CHECK(observe(w,50,-1)==-1);
    CHECK(w.count(5)==255 && w.count(6)==0);
    w.flags=Begun;
    CHECK(observe(w,50,-1)==-1 && ((w.trace().last>>42)&255)==255);
    CHECK(observe(w,50,40)==40 && ((w.trace().last>>42)&255)==254);
    CHECK(observe(w,50,3)==3 && ((w.trace().last>>32)&1023)==8);
    w.number++; observe(w,50,2); CHECK(((w.trace().last>>32)&1023)==4);
    w.layer++; observe(w,50,1); CHECK(((w.trace().last>>32)&1023)==2);
    for(int k=0;k<5000;++k) observe(w,50,0);
    CHECK((w.trace().last>>52)==4095 && w.count(6)==255 && w.count(7)==255);
}

int main(int argc, char** argv) {
    CHECK(argc>1);
    gates();
    for(int i=1;i<argc;++i) {
        const int available=std::atoi(argv[i]);
        CHECK(available==3 || available==5 || available==6 || available==9);
        World w;
        CHECK(startup(w,10,false));
        CHECK(observe(w,50,available)==available);
        CHECK(w.count(0)==1 && w.count(available==3?1:available==5?2:available==6?3:4)==1);
        CHECK(w.count(5)==0 && w.count(6)==0 && !w.trace().last);
        w.flags=Begun | 1;
        for(int value=available-1;value>=0;--value) {
            CHECK(!startup(w,10,false));
            CHECK(observe(w,50,value)==value);
            CHECK(((w.trace().last>>42)&255)==unsigned(value));
            CHECK((w.trace().last&0xffffffff)==w.number && ((w.trace().last>>50)&3)==w.layer);
            CHECK((w.trace().last>>52)==unsigned(available-value));
        }
        CHECK(!startup(w,10,false) && w.count(0)==1);
        CHECK(w.count(6)==unsigned(available) && w.count(7)==1);
        CHECK(((w.trace().last>>32)&1023)==(Word(1)<<available)-1);
        const auto& t=w.trace();
        std::printf("%d %llu %llu\n",available,(unsigned long long)t.counts,(unsigned long long)t.last);
    }
}
