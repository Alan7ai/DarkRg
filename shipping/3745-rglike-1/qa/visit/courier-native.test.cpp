#include <cassert>
#include <cstdint>
#include <cstring>
#include <type_traits>
#include "../../framework/native/VisitSelection.hpp"

using Address=std::uint64_t;
namespace portal_round { using Name=std::uint64_t; }
constexpr unsigned BoxInventoryId=0x88, ObjectName=0x18;
constexpr unsigned RegisteredBoxes=0x190, RegisteredBoxCount=0x198, RegisteredBoxCapacity=0x19c;
constexpr std::uint8_t ExpressmanInventory=40, InactiveInventory=0;

template<class T> T Read(Address base,unsigned offset) {
    T result{};
    std::memcpy(&result,reinterpret_cast<void*>(base+offset),sizeof(result));
    return result;
}
template<class T> void Write(Address base,unsigned offset,T value) {
    std::memcpy(reinterpret_cast<void*>(base+offset),&value,sizeof(value));
}

namespace dnd_round3701 {
struct Key {};
struct State { Key key; Address inventory{},box[2]{},boxName[2]{}; unsigned registering{}; } state;
bool permits[3]{};
State& LayoutState(Address){return state;}
bool VisitOpen(Address,Key,unsigned visit){return permits[visit];}
struct RegistrationScope { unsigned& lock; RegistrationScope(unsigned& n):lock(n){lock=1;} ~RegistrationScope(){lock=0;} };
enum class CourierStage : unsigned {Actor=1,World,Room,Controller,Page,Permit,Owner,Scan,ForeignActive,
    MissingOwnedBox,Create,Register,Bind,Bound,WrongPage,WrongBoxShape,PreviousStillOpen,DuplicateCreated};
struct CourierTrace {
    struct { unsigned count{},active{},wanted{},previous{}; Address activeName{},wantedName{},createdName{}; } attempt;
    CourierStage stage{};
    void mark(CourierStage value){stage=value;}
};
}

struct NativeObject {
    alignas(8) unsigned char bytes[0x320]{};
    Address id(){return reinterpret_cast<Address>(bytes);}
};
NativeObject inventory, backpack, first, second, foreign;
Address list[4]{};
unsigned allocations=0;
unsigned registrations=0;
bool failRegistration=false;

void prepareBox(NativeObject& box,Address name,unsigned char id) {
    Write<Address>(box.id(),ObjectName,name);
    Write<std::uint8_t>(box.id(),BoxInventoryId,id);
}
Address find(Address playerInventory,std::uint8_t id) {
    assert(playerInventory==inventory.id());
    auto count=Read<int>(inventory.id(),RegisteredBoxCount);
    for(int i=0;i<count;++i) if(Read<std::uint8_t>(list[i],BoxInventoryId)==id) return list[i];
    return 0;
}
Address create(Address playerInventory,std::uint8_t id) {
    assert(playerInventory==inventory.id() && id==ExpressmanInventory);
    ++allocations;
    auto& box=allocations==1 ? first : second;
    prepareBox(box,100+allocations,id);
    return box.id();
}
void add(Address playerInventory,Address box) {
    assert(playerInventory==inventory.id());
    ++registrations;
    if(failRegistration) return;
    auto count=Read<int>(inventory.id(),RegisteredBoxCount);
    list[count++]=box;
    Write<int>(inventory.id(),RegisteredBoxCount,count);
}
template<class F> F Native(Address,unsigned rva) {
    if constexpr(std::is_same_v<F,Address(*)(Address,std::uint8_t)>) {
        if(rva==0x64B9590) return find;
        if(rva==0x66D5400) return create;
    } else if constexpr(std::is_same_v<F,void(*)(Address,Address)>) {
        if(rva==0x64A9B70) return add;
    }
    assert(false);
    return nullptr;
}
bool IsCourierBox(Address,Address box,Address playerInventory) {
    return playerInventory==inventory.id() && (box==first.id() || box==second.id() || box==foreign.id());
}

#include "courier-acquire.generated.inc"

using dnd_round3701::state;
using dnd_round3701::permits;
using dnd_round3701::CourierStage;
using dnd_round3701::CourierTrace;
void reset() {
    inventory=backpack=first=second=foreign={};
    state={}; allocations=registrations=0; failRegistration=false;
    permits[1]=true; permits[2]=false;
    list[0]=backpack.id(); list[1]=list[2]=list[3]=0;
    prepareBox(backpack,99,2);
    Write<Address>(inventory.id(),RegisteredBoxes,reinterpret_cast<Address>(list));
    Write<int>(inventory.id(),RegisteredBoxCount,1);
    Write<int>(inventory.id(),RegisteredBoxCapacity,4);
}
Address acquire(unsigned visit,CourierTrace& trace) { return AcquireCourierBox(1,inventory.id(),2,3,visit,trace); }
int main() {
    CourierTrace trace{};
    // Ordinary operation: transfer in room 1, independently allocate room 2,
    // and close/reopen the second receiver without losing either box.
    reset();
    assert(acquire(1,trace)==first.id());
    Write<unsigned>(first.id(),0x90,0xAABBCCDD);
    Write<std::uint8_t>(first.id(),BoxInventoryId,0);
    assert(acquire(1,trace)==first.id());
    Write<std::uint8_t>(first.id(),BoxInventoryId,0);
    permits[1]=false; permits[2]=true;
    assert(acquire(2,trace)==second.id());
    assert(allocations==2 && registrations==2 && state.box[0]!=state.box[1]);
    assert(Read<unsigned>(first.id(),0x90)==0xAABBCCDD);
    Write<std::uint8_t>(second.id(),BoxInventoryId,0);
    assert(acquire(2,trace)==second.id());
    assert(allocations==2 && registrations==2);

    // A known first-room box can still be active when the terminal F arrives.
    // Suspend only after the first permit is closed; preserve its cargo.
    reset();
    assert(acquire(1,trace)==first.id());
    Write<unsigned>(first.id(),0x90,0xAABBCCDD);
    permits[2]=true;
    assert(acquire(2,trace)==0 && trace.stage==CourierStage::PreviousStillOpen);
    assert(find(inventory.id(),40)==first.id());
    permits[1]=false;
    assert(acquire(2,trace)==second.id());
    assert(Read<std::uint8_t>(first.id(),BoxInventoryId)==0);
    assert(Read<unsigned>(first.id(),0x90)==0xAABBCCDD);

    // Foreign active registration, missing owned box and changed owner remain
    // non-recoverable within this transaction. Never create a replacement.
    reset();
    prepareBox(foreign,500,40); add(inventory.id(),foreign.id());
    assert(acquire(1,trace)==0 && trace.stage==CourierStage::ForeignActive);
    assert(allocations==0);
    reset();
    assert(acquire(1,trace)==first.id());
    Write<int>(inventory.id(),RegisteredBoxCount,1);
    assert(acquire(1,trace)==0 && trace.stage==CourierStage::MissingOwnedBox);
    assert(allocations==1);
    state.inventory=foreign.id();
    assert(acquire(1,trace)==0 && trace.stage==CourierStage::Owner);
    reset();
    permits[1]=false; permits[2]=true;
    assert(acquire(2,trace)==first.id()); // first native allocation is in visit 2
    assert(state.box[0]==0 && state.box[1]==first.id());
}
