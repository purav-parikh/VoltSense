#include "controller.h"
#ifdef _WIN32
#include <windows.h>
static uint32_t milliseconds() { return GetTickCount(); }
#else
#include <time.h>
static uint32_t milliseconds() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return uint32_t(t.tv_sec)*1000+t.tv_nsec/1000000;
}
#endif
#include <string.h>
int main() {
    vs::State state;
    char line[1024], reply[48];
    while (fgets(line,sizeof line,stdin)) {
        line[strcspn(line,"\r\n")]=0;
        // The desktop has no LED. Evaluate elapsed silence before the next frame.
        vs::evaluate(state,line,milliseconds(),reply);
        puts(reply);
        fflush(stdout);
    }
}
