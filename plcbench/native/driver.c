/* Offline adapter to the compiled BenchProbe. One serial clock, no I/O. */
#include <string.h>
#include "iec_std_lib.h"
#include "accessor.h"
#include "POUS.h"
#include "POUS.c"

TIME __CURRENT_TIME;
typedef BENCHPROBE_data__ Probe;

static TIME from_ms(int ms) {
    return (TIME){ .tv_sec=ms/1000, .tv_nsec=(ms%1000)*1000000 };
}

static int to_ms(TIME value) {
    return value.tv_sec*1000 + value.tv_nsec/1000000;
}

int probe_bytes(void) { return sizeof(Probe); }

void probe_init(Probe *p, int kind, int outer, int pv, int pt_ms) {
    memset(p, 0, sizeof *p);
    BENCHPROBE_init__(p, 0);
    p->KIND.value = kind;
    p->WITHEDGE.value = outer;
    p->PRESET.value = pv;
    p->DURATION.value = from_ms(pt_ms);
}

int probe_scan(Probe *p, int input, int ms) {
    __CURRENT_TIME = from_ms(ms);
    p->HIGH.value = input & 1;
    p->CLEARBIT.value = input >> 1;
    BENCHPROBE_body__(p);
    return p->OBSERVED.value;
}

/* Experimental field-transfer policy at the end of a scan. */
void probe_change(Probe *p, int policy) {
    if (policy == 1) {
        probe_init(p, p->KIND.value, p->WITHEDGE.value,
                   p->PRESET.value, to_ms(p->DURATION.value));
        return;
    }
    if (policy == 2) p->UPCOUNT.CV.value = p->DOWNCOUNT.CV.value = 0;
    if (policy == 2 || policy == 3 || policy == 5)
        p->UPCOUNT.CU_T.M.value = p->DOWNCOUNT.CD_T.M.value = 0;
    if (policy == 4 || policy == 5) p->RISE.M.value = 0;
}

/* State projections are observations of the library, never injected inputs. */
void probe_read(const Probe *p, int *x) {
    x[0]=x[1]=x[2]=0;
    switch (p->KIND.value) {
        case 0: x[0]=p->UPCOUNT.CV.value; x[1]=p->UPCOUNT.CU_T.M.value; x[2]=p->RISE.M.value; break;
        case 1: x[0]=p->DOWNCOUNT.CV.value; x[1]=p->DOWNCOUNT.CD_T.M.value; x[2]=p->RISE.M.value; break;
        case 2: x[0]=p->RESETFIRST.Q1.value; break;
        case 3: x[0]=p->SETFIRST.Q1.value; break;
        case 4: x[0]=p->DELAYEDON.STATE.value; x[1]=p->DELAYEDON.PREV_IN.value;
                x[2]=to_ms(p->DELAYEDON.ET.value); break;
        case 5: x[0]=p->DELAYEDOFF.STATE.value; x[1]=p->DELAYEDOFF.PREV_IN.value;
                x[2]=to_ms(p->DELAYEDOFF.ET.value); break;
    }
}
