FUNCTION_BLOCK MEMOCASE0
VAR_INPUT
 valid : BOOL;
 sampleIn : LREAL;
END_VAR
VAR_OUTPUT
 remember : BOOL;
 saved : LREAL;
END_VAR
remember := valid;
saved := SEL(valid, LREAL#0.0, sampleIn);
END_FUNCTION_BLOCK

FUNCTION_BLOCK MEMOCASE1
VAR_INPUT
 valid : BOOL;
 sampleIn : LREAL;
END_VAR
VAR_OUTPUT
 remember : BOOL;
 saved : LREAL;
END_VAR
remember := TRUE;
saved := SEL(valid, LREAL#0.0, sampleIn);
END_FUNCTION_BLOCK

FUNCTION_BLOCK MEMOCASE2
VAR_INPUT
 valid : BOOL;
 sampleIn : LREAL;
END_VAR
VAR_OUTPUT
 remember : BOOL;
 saved : LREAL;
END_VAR
remember := remember OR valid;
saved := SEL(valid, LREAL#0.0, sampleIn);
END_FUNCTION_BLOCK

FUNCTION_BLOCK MEMOCASE3
VAR_INPUT
 valid : BOOL;
 sampleIn : LREAL;
END_VAR
VAR_OUTPUT
 remember : BOOL;
 saved : LREAL;
END_VAR
IF valid THEN
remember := TRUE;
saved := sampleIn;
ELSIF NOT remember THEN
saved := LREAL#0.0;
END_IF;
END_FUNCTION_BLOCK
