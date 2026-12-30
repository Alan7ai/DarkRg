// Standalone compatibility check for the same read-only request used by the game button.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../framework/native/StartGate3745.hpp"
int main(int argc,char**argv) {
    if(argc!=2 && (argc!=3 || strcmp(argv[2],"--normal")!=0))return 2;
    auto nonce=strtoull(argv[1],nullptr,10);
    auto open=+[](const char16_t*name,unsigned mode,unsigned share,void*,unsigned how,unsigned flags,void*)->void* {
        return CreateFileW(reinterpret_cast<const wchar_t*>(name),mode,share,nullptr,how,flags,nullptr);
    };
    auto read=+[](void*h,void*p,unsigned n,unsigned*got,void*)->bool {
        DWORD bytes=0;
        bool ok=ReadFile(h,p,n,&bytes,nullptr);
        *got=bytes;
        return ok;
    };
    auto reply=local_start::request(nonce,open,read,CloseHandle,argc==3);
    printf("%llu\n",reply);
    return 0;
}
