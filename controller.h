#pragma once
#include <stdint.h>
#include <stdio.h>
#include <limits.h>

namespace vs {
enum Fault { High=1, Low=2, Hot=4, Spread=8, Stop=16, Link=32 };
struct State {
    int sequence=-1, latch=0;
    uint32_t last=0;
    bool ready=false, running=false;
    void tick(uint32_t now) {
        if (running && uint32_t(now-last)>=500) {
            latch |= Link;
            running=false;
        }
    }
};

// Strict signed decimal, no whitespace, saturating conversions or empty fields.
inline bool parse(const char* p, int* fields) {
    for (int i=0; i<27; ++i) {
        bool negative=*p=='-';
        if (negative) ++p;
        if (*p<'0' || *p>'9') return false;
        int64_t n=0;
        while (*p>='0' && *p<='9') {
            n=n*10+(*p++-'0');
            if (n>int64_t(INT_MAX)+negative) return false;
        }
        fields[i]=int(negative ? -n : n);
        if (*p != (i==26 ? '\0' : ',')) return false;
        ++p;
    }
    return fields[0]>=0 && fields[1]>=0 && fields[1]<=2 &&
           fields[2]>=0 && fields[2]<=2;
}

inline int faults(const int* f) {
    int bits=f[2]==1 ? Stop : 0;
    int lo=f[3], hi=lo;
    for (int i=3; i<15; ++i) {
        if (f[i]>4200) bits |= High;
        if (f[i]<3000) bits |= Low;
        if (f[i+12]>=550) bits |= Hot;
        if (f[i]<lo) lo=f[i];
        if (f[i]>hi) hi=f[i];
    }
    if (int64_t(hi)-lo>200) bits |= Spread;
    return bits;
}

// Only a fresh valid frame feeds the deadline. Caller owns a 48-byte buffer.
inline void evaluate(State& s, const char* frame, uint32_t now, char* out) {
    s.tick(now);
    int f[27]={-1};
    const bool valid=parse(frame,f);
    if (valid && f[0]<=s.sequence) {
        snprintf(out,48,"%d,32,%d,0",f[0],s.latch);
        return;
    }
    int active=Link;
    if (valid) {
        s.sequence=f[0];
        s.last=now;
        active=faults(f);
        if (!active && !f[1]) {
            s.ready=true;
            if (f[2]==2) s.latch=0;
        }
    }
    s.latch |= active;
    bool allowed=s.ready && !s.latch;
    s.running=allowed && f[1]!=0;
    snprintf(out,48,"%d,%d,%d,%d",f[0],active,s.latch,int(allowed));
}
}
