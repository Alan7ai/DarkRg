#include "ruins-sky-hr-grade-3686.hpp"

using ruins_hr::Address;

extern "C" __attribute__((noinline)) void DndFixedHrGradeSet(Address spawner, Address resource, int) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x666F9D4;
    const auto grade = ruins_hr::Grade(image, spawner, resource);
    using Setter = void (*)(Address, Address, int);
    reinterpret_cast<Setter>(image + 0x666FF30)(spawner, resource, grade);
}

extern "C" __attribute__((noinline)) void DndFixedHrGradeDirectA(Address resource, int, Address output) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x666DFA2;
    ruins_hr::Direct(image, resource, output);
}

extern "C" __attribute__((noinline)) void DndFixedHrGradeDirectB(Address resource, int, Address output) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6661078;
    ruins_hr::Direct(image, resource, output);
}
