FUNCTION_BLOCK LD_MEMORY_0153D16C6C74
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := NOT(S1_Ein) OR NOT(S0_Aus) AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_033A268A1EC6
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := stob_pb;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_03457BB632DC
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR S2 AND S1 OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_0385141278EF
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_03EB120E4BE0
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := beam_clear AND NOT(fail_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_055849C40539
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S2) AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_0629C55D9642
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR NOT(S1);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_07F6F82AC5E0
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_08100AD6A6D5
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(beam_clear) AND NOT(pass_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_0885EB95325B
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_0A62E06C9175
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S2 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_0A7B94CB4706
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_0C6C30872427
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND NOT(fail_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_0C96DF609781
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND NOT(S2) OR S2 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_0D58C712ECA4
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR NOT(S2) AND NOT(S1) OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_0DC0C83CAFDB
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_0EA3F530B9DF
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR NOT(S4);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_0F0F45CE8F42
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S2 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_1120D34FFEE8
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S1 OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_116CD88368C7
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR NOT(S2);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_11AA337F5407
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(motor_down);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_1333A52B6A65
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND NOT(S1) OR S2 AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_1488D5E34677
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR NOT(S2) AND S1 OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_1668D8E53ADA
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := close_pb;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_16EA37EAB78F
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND pass_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_16FCCC644C7C
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := beam_clear AND pass_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_182A059F23C1
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND NOT(S1) OR S3 AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_18A707F6D602
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(beam_clear) AND beam_clear;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_19208B8D8084
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR S2 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_19D05132033D
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND NOT(S1) OR NOT(S2) AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_19E06C8AFDB0
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(motor_up);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_1BB067AE52B1
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := beam_clear AND NOT(pass_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_1CC41655FECD
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND NOT(pass_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_1DFEEC535D1F
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (NOT(K1_Motor) OR S1_Ein);
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_1E1E4B908A06
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := top_limit;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_1F95457756D1
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(pass_flag) AND NOT(pass_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_223FDB5F9DDA
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR NOT(S2) AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_226E3DCA9861
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_232B030CEF91
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND NOT(S2) OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_277E4ADA5867
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(beam_clear) AND pass_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_27A4325353EE
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_2872EC6A11B3
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := NOT(S0_Aus) AND (K1_Motor OR NOT(S1_Ein));
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_2A4BF3CF6145
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_2B1A8752FB43
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR NOT(S4);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_2BD2E8F2D38C
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR S2 AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_2C7709EA3645
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(bottom_limit);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_2D4783D6EA03
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR S2 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_2DECAB987D29
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND S2 OR NOT(S2) AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_2F65B2E3B168
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND NOT(S1) OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_2FF4C3DA2706
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := NOT(S1_Ein) OR S0_Aus AND NOT(K2_Motor);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_30368E162DCF
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(open_pb);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_318628D3BF77
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(beam_clear) AND NOT(fail_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_34C5BDFFACF1
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := beam_clear AND fail_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_3512043E1AC4
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(pass_flag) AND NOT(fail_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_35C07E1EDC1A
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR S2 AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_368A29A66B7E
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR NOT(S1);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_385087FB8CBF
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S2 OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_39D9EF8631EB
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR S2 AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_3A6975BCBE30
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR S2 AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_3B63AE9658A8
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_3D9486AB7A29
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_3ED2D5C07482
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR NOT(S3);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_40CB2E57CEC8
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR NOT(S2);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_41DA378ED362
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := S2 AND NOT(S1) OR S2 AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_431D07703F41
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := fail_flag AND fail_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_45A05ACBACD8
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := NOT(S0_Aus) AND (NOT(K1_Motor) OR S1_Ein);
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_45CFF27D9AD3
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_4646544EA9D0
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND NOT(S1) OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_46776667980A
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := fail_flag AND pass_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_47B0C8768DF1
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := beam_clear AND NOT(beam_clear);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_482EF77E1B6A
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := top_limit;
  shut_lamp := bottom_limit;
  ajar_lamp := bottom_limit AND top_limit;
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_48D84481435B
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := NOT(S3) OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_5032CD63E700
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR NOT(S2) AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_514C330F2450
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND NOT(S1) OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_52A1C626C093
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR NOT(S2) AND NOT(S1) OR S3 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_52A687139E6C
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR S2 AND NOT(S1) OR S3 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_537EA4D3C398
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(ready);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_53D53742F948
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := ready;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_595C81929289
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := top_limit;
  shut_lamp := bottom_limit;
  ajar_lamp := bottom_limit AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_595E9B0BBDE6
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(pass_flag) AND fail_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_5B579CEC831F
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR NOT(S3);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_5BA96EA0EE77
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_5CF356EACBF7
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR NOT(S1_Ein));
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_5D8AEF18389B
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND NOT(S2) OR NOT(S2) AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_5DDD9AC4D29E
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(fail_flag) AND beam_clear;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_5E5C052DD567
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_5E946A3AC6B9
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND NOT(S1) OR S3 AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_5EEBE3BAE82A
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := NOT(S1_Ein) OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_5F7706C71BB0
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := open_pb;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_6285F7C5D4C5
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND NOT(beam_clear);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_63D94666BB4E
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(fail_flag) AND NOT(beam_clear);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_650F634AF49D
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND S2 OR S2 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_674FEA96D1E8
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR S2 AND S1 OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_6A6705344EB8
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND NOT(S1) OR S3 AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_6A73999AD0CB
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_6BB0038FE5FB
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S1 OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_6C0AA329E1E7
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR S2 AND NOT(S1) OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_6D5C8062EAF4
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND S2 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_6EB7EC801681
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND S2 OR NOT(S2) AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_70E1EAE7E4BB
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND NOT(S2) OR NOT(S2) AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_722769C0AE9B
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_73FAA2550BF6
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_75775E3CCED6
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := NOT(S0_Aus) AND (NOT(S1_Ein) OR NOT(K1_Motor));
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_78128F53A181
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND beam_clear;
  red_out := fail_flag AND NOT(beam_clear);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_7D06EA9BED3B
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := bottom_limit;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_7D1F29FDCDA7
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_7FF0B0EFA03E
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR NOT(S2);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_80026D28EFB1
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S1 OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_80CEF6673BD6
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR NOT(S2) AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_82E889C68EFC
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_843B4991B617
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR NOT(S1);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_84621231A5D8
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S1 OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_84D5F76DAFC8
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_85A3B27BC359
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND NOT(S1) OR S3 AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_86F97AC296C9
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR NOT(S2) AND NOT(S1) OR S3 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_8957F20E9DC9
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND NOT(S1) OR S2 AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_89AE0C79982E
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_8A100FA7C756
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND beam_clear;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_8A35A0D2FCFF
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S2) AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_8AB2964403DB
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND beam_clear;
  red_out := NOT(fail_flag) AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_8B0B3964C458
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR NOT(S2) AND S1 OR S3 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_8C2A88FA9B7F
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(remote_open);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_8CE65C6065EC
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND NOT(S1) OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_8E541B895E0B
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_8F4F7A0C9FD9
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND NOT(S1) OR NOT(S2) AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_91B5D78AF8E5
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR NOT(S1);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_9385658CCF2C
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S2 OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_939CAECA8424
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR S2 AND S1 OR S3 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_93F97E85D793
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(stob_pb);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_9497B5D1EBB5
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(pass_flag) AND NOT(beam_clear);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_979A0FF46A51
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S2) AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_97A51293D774
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := NOT(S3) OR NOT(S2) AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_9917711286C5
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S2) AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_99EC1908B66A
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR NOT(S3);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_99EC321F2CDB
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_9A22BE6ECD27
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND NOT(S1) OR S3 AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_9E99CA01F74D
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND beam_clear;
  red_out := NOT(fail_flag) AND NOT(beam_clear);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_9F232E0EC78D
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND NOT(S2) OR NOT(S2) AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_9F48F816ED8D
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR S2 AND S1 OR S3 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_A0E8B020E884
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(fail_flag) AND fail_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_A431D24AD4D6
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := S2 AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_A4CA028E7332
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := NOT(S3) OR NOT(S2) AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_A89C53B6EB1D
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR S2 AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_A91F0593C29E
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := motor_down;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_AAF9E0843DA6
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND NOT(S2) OR S2 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_AB1FC11E7306
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_AD6BDD70B018
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(fail_flag) AND NOT(pass_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_AE0FC48822E9
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR S2 AND NOT(S1) OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_AFC680F5FD28
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(top_limit);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_B21C26D80499
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S2) AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_B239B13ED705
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_B2EE20150B9B
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := NOT(close_pb);
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_B3812B3B950B
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := S1_Ein OR NOT(S0_Aus) AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_B502CF9BC91A
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_B6DC495661F1
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_B731B7DB86DE
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR S2 AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_B84A2FA8E28F
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR NOT(S3);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_B95E0F63C9F4
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND S1 OR S3 AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_B9909449A476
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S4 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_B9A55D75BA8D
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := remote_open;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_B9EBC4E60877
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(beam_clear) AND fail_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_BA31E744852A
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_BAC8C9064CF4
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_BB5963EBDF12
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := NOT(S3) OR S2 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_BD2540AFFC36
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := motor_up;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND NOT(top_limit);
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_BE73CD6623C5
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_BE83C6CB3654
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR NOT(S4);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_C0B80E2F51FA
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND S2 OR NOT(S2) AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_C1D1DCBED8D6
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S2) AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_C4DA6D3B2150
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND NOT(S2) OR NOT(S2) AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_C66A9988010A
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (NOT(S1_Ein) OR NOT(K1_Motor));
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_C866EE81121D
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(fail_flag) AND pass_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_C8B3708BD810
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_CBF3844DD528
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_CD339B45FB42
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(pass_flag) AND beam_clear;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_CDED59B806A5
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S1 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_CE40920533E5
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := S1_Ein OR NOT(S0_Aus) AND NOT(K2_Motor);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_CECB8117CBCE
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S1) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_CEF3465E1D34
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := NOT(S1_Ein) OR NOT(S0_Aus) AND NOT(K2_Motor);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_D098155E67F7
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S2) AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_D16AABCECB6F
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S1 OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_D1916D57674D
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR NOT(S2);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_D2389BCAB23B
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S1;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_D6BE6FA1F42A
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND NOT(S2) OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_D717EFD6B437
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_D750F2E794FC
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_D7B5BDE80B8B
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_D8FD024ADD17
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(pass_flag) AND pass_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_D977691F9183
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := fail_flag AND NOT(pass_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_DBEDFE60FF22
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_DCF825E972BD
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND S2 OR S2 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_DD1557E1DE14
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := beam_clear AND beam_clear;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_DDFFA88A4543
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := NOT(S0_Aus) AND (K1_Motor OR S1_Ein);
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_DE66A89002F6
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S1) OR NOT(S3) AND S2 OR NOT(S2) AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_DEF2F3D78C7E
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S3) AND S2 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_DF041F2EE5D5
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S3) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_E09E38ACEDD3
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_E2C18BA5C4D6
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_E3E5D6A02549
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_E3F286F27EB9
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND NOT(S2) OR NOT(S2) AND NOT(S1) OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_E559A48FDC88
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S1 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_E5C4C797F053
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := S1_Ein OR S0_Aus AND NOT(K2_Motor);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_E5E4969EC926
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR NOT(S4);
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_E63BB268176C
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := fail_flag AND NOT(fail_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_E6F163253C77
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_E85E85C8B12C
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := fail_flag AND beam_clear;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_EA91EEE9639E
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S2 OR S2;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_EAA3DCA0CEFF
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := S2 AND S1 OR S2 AND S1;
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_EB28F234D854
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND S1 OR S3 AND NOT(S1) OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_ECB2379DF567
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := S3 OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR NOT(S2) AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_F067B7A86FDC
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S4) OR S3;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_F22F7ECF2167
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR S2 AND NOT(S1) OR S3 AND NOT(S1);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_F27E9F6BF902
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR NOT(S2) AND S1 OR S3 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_F2C3056AF406
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := fail_flag AND NOT(beam_clear);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_GARAGE_F33019A5FE9B
VAR_INPUT
  open_pb : BOOL;
  close_pb : BOOL;
  stob_pb : BOOL;
  top_limit : BOOL;
  bottom_limit : BOOL;
  remote_open : BOOL;
END_VAR
VAR
  motor_up : BOOL;
  motor_down : BOOL;
  open_lamp : BOOL;
  shut_lamp : BOOL;
  ajar_lamp : BOOL;
  ready : BOOL;
END_VAR
  motor_up := NOT(motor_down) AND NOT(top_limit) AND NOT(stob_pb) AND (motor_up OR open_pb OR remote_open);
  motor_down := NOT(motor_up) AND NOT(bottom_limit) AND NOT(stob_pb) AND (motor_down OR ready AND close_pb);
  open_lamp := top_limit;
  shut_lamp := bottom_limit;
  ajar_lamp := NOT(bottom_limit) AND top_limit;
  IF NOT(stob_pb) AND NOT(remote_open) AND NOT(close_pb) AND NOT(open_pb) AND NOT(motor_down) AND NOT(motor_up) THEN
    ready := TRUE; (*set*)
  END_IF;
  IF motor_down OR motor_up THEN
    ready := FALSE; (*reset*)
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_F55B4BE76CF8
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(fail_flag) AND NOT(fail_flag);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_MEMORY_F7E490E57331
VAR_INPUT
  S1_Ein : BOOL;
  S0_Aus : BOOL;
END_VAR
VAR
  K1_Motor : BOOL;
  K2_Motor : BOOL;
END_VAR
  K1_Motor := S0_Aus AND (K1_Motor OR S1_Ein);
  K2_Motor := S1_Ein OR S0_Aus AND K2_Motor;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_LOGIC_F97271DCFB44
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
  S4 : BOOL;
END_VAR
VAR
  H1_Und : BOOL;
  H2_Oder : BOOL;
  H3_Nicht : BOOL;
  H4_Kombi : BOOL;
END_VAR
  H1_Und := S2 AND S1;
  H2_Oder := NOT(S2) OR S4;
  H3_Nicht := NOT(S1);
  H4_Kombi := S3 OR S2 AND S1;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_FA0AFDC2EB81
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := S2 AND NOT(S1) OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND S1 OR S3 AND S1 OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_FB0BF98ADE77
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S1 OR NOT(S2) AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_FC68426A0C39
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S2) AND S1 OR S3 AND NOT(S1) OR S3 AND S2;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_FC7E8338826D
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := S2 AND NOT(S1) OR S3 AND S1 OR S3 AND NOT(S2);
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_FD122ADB0541
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := NOT(beam_clear) AND NOT(beam_clear);
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_STATION_FD53B532121C
VAR_INPUT
  beam_clear : BOOL;
  pass_flag : BOOL;
  fail_flag : BOOL;
END_VAR
VAR
  green_out : BOOL;
  red_out : BOOL;
END_VAR
  green_out := pass_flag AND fail_flag;
  red_out := fail_flag AND beam_clear;
END_FUNCTION_BLOCK

FUNCTION_BLOCK LD_VOTE_FDFE0D5A0343
VAR_INPUT
  S1 : BOOL;
  S2 : BOOL;
  S3 : BOOL;
END_VAR
VAR
  H1_Licht : BOOL;
  H2_Mehrheit : BOOL;
END_VAR
  H1_Licht := NOT(S2) AND S1 OR S2 AND NOT(S1);
  H2_Mehrheit := NOT(S3) AND S2 OR NOT(S2) AND S1 OR S3 AND NOT(S1);
END_FUNCTION_BLOCK
