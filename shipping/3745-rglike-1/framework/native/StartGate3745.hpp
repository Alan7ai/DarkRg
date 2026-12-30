#pragma once
// The lobby supplies no seed or inventory. Opening this run's local channel
// requests a single server-owned publication for the selected character.
namespace local_start {
using Number = unsigned long long;
inline bool pathFor(Number nonce,char16_t (&path)[64],bool normalDungeon=false){
    if(!nonce)return false;
    constexpr char16_t prefix[]=u"\\\\.\\pipe\\DND-local-3745-";
    constexpr char16_t hex[]=u"0123456789abcdef";
    unsigned n=0;
    for(;prefix[n];++n)path[n]=prefix[n];
    for(int shift=60;shift>=0;shift-=4)path[n++]=hex[(nonce>>shift)&15];
    // A preselected Normal card may not send another lobby selection.
    // Keep the same read-only request and give it its own run-local name.
    if(normalDungeon){
        constexpr char16_t suffix[]=u"-normal";
        for(unsigned i=0;suffix[i];++i)path[n++]=suffix[i];
    }
    path[n]=0;
    return true;
}
template<class Open,class Read,class Close>
inline Number request(Number nonce, Open open, Read read, Close close, bool normalDungeon=false){
    char16_t path[64];
    if(!pathFor(nonce,path,normalDungeon)||!open||!read||!close)return 0;
    // Read-only, local, anonymous SQOS. Never give the peer an impersonation
    // token, a role, process handle, install path or inventory data.
    auto handle=open(path,0x80000000u,0,nullptr,3,0x100000u,nullptr);
    if(!handle||handle==reinterpret_cast<void*>(~Number(0)))return 0;
    Number value=0;
    unsigned bytes=0;
    const bool ok=read(handle,&value,sizeof(value),&bytes,nullptr);
    close(handle);
    return ok&&bytes==sizeof(value)&&value<=0x7fffffffu ? value:0;
}
}
