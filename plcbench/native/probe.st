FUNCTION_BLOCK BenchProbe
VAR_INPUT
    kind : INT;
    withEdge : BOOL;
    high : BOOL;
    clearBit : BOOL;
    preset : INT;
    duration : TIME;
END_VAR
VAR_OUTPUT
    observed : BOOL;
END_VAR
VAR
    rise : R_TRIG;
    pulse : BOOL;
    upCount : CTU;
    downCount : CTD;
    resetFirst : RS;
    setFirst : SR;
    delayedOn : TON;
    delayedOff : TOF;
END_VAR
IF withEdge THEN
    rise(CLK := high);
    pulse := rise.Q;
ELSE
    pulse := high;
END_IF;
CASE kind OF
    0: upCount(CU := pulse, R := clearBit, PV := preset);
       observed := upCount.Q;
    1: downCount(CD := pulse, LD := clearBit, PV := preset);
       observed := downCount.Q;
    2: resetFirst(S := high, R1 := clearBit);
       observed := resetFirst.Q1;
    3: setFirst(S1 := high, R := clearBit);
       observed := setFirst.Q1;
    4: delayedOn(IN := high, PT := duration);
       observed := delayedOn.Q;
    5: delayedOff(IN := high, PT := duration);
       observed := delayedOff.Q;
END_CASE;
END_FUNCTION_BLOCK
