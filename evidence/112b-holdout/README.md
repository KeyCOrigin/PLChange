# Exp112b · 公开源码的第二次跨仓首测

[候选冻结](../111-intake/README.md) · [提取规则](../../docs/exp112-protocol.md) · [按文件结果](result/coverage.jsonl.gz) · [未覆盖](result/rejected.jsonl.gz) · [原生回放](capture/native.jsonl.gz) · [复核](checks.txt)

359 仓的 522 个候选文件全部取得。旧提取器能处理 13 仓、13 份文件，扩展版能处理 23 仓、27 份文件，未丢失原有仓库。14 仓有直接给出时间值的片段，另 9 仓需要假设计时器参数。三块接线见于 5 仓、7 份文件。495 个文件未提取到合格结构。覆盖率的分母含教学、库、样例与项目源码，只衡量该搜索清单内的覆盖。

去重后有 41 个模板，含 7 个三块模板。相对[旧集](../112a-regression/README.md)，36 个模板键首次出现，忽略时间值后仍有 25 个新拓扑，来自 11 仓。按固定参数展开并去重后共 68 实例。1,543 组时序的 Python 与 MATIEC 结果一致，399 组至少有一次重置令下游输出改变。两者共享接线提取结果。分歧可见和重置位置可识别是两个问题，后者见[补测首测](../113b-campaign/README.md)。

## 入选来源

链接指向固定版本。括号内是程序单元内的调用位置，与网页行号可能不同。模板键只列前六位，完整键、取样文件标识和摘要见[提取清单](extraction/inventory.jsonl.gz)。仅运行根据局部接线生成的匿名程序。

| 公开仓库与对应文件 | 模板与位置 |
| --- | --- |
| [ACCautomation-coder/acc-plc-simulator-examples](https://github.com/ACCautomation-coder/acc-plc-simulator-examples/blob/e969a7ad0a9cc3de6dd8ca88dc1bb0cc4cf83c3f/timers-ton-tof-rto/acc-example-timers-ton-tof-rto.st) | dddabb (20,23)、f4da20 (20,23,28)、516a28 (23,28) |
| [adrians-cci/bench-test](https://github.com/adrians-cci/bench-test/blob/054a42d44be5dbc2ce1e5da1ea316189d0ee9775/Hobbes_Automation/Theseus/Theseus/POUs/Function_Blocks/FB_Door_Closed.TcPOU) | a1f473 (17,18) |
| [badi-sh/nexus-ot](https://github.com/badi-sh/nexus-ot/blob/ff4e0ed606dc2ae9c39319e13df8be7721553fb6/backend/st_files/nexus_logic.st) | 697e4c (477,478)、4f58be (163,164) |
| [BhnAnkerAndersen/Building-Blocks-Library](https://github.com/BhnAnkerAndersen/Building-Blocks-Library/blob/66ead53010626a476d53dd23e00c5b6ec175cd53/BuildingBlocks/POUs/FB_ClockPulsOnOff.TcPOU) | e71dab (18,19) |
| [damoreluc/Esempio_MSF_ST_NewStep](https://github.com/damoreluc/Esempio_MSF_ST_NewStep/blob/32a5ac08f3e4dba1ea150947a850ed3f7e35a12e/Esempio_MSF_ST_NewStep/Esempio_MSF_ST_NewStep/POUs/StateMachine/FB/FB_MSF.TcPOU) | 125253 (82,86) |
| [damoreluc/FillerMachine_3_CompleteMachine](https://github.com/damoreluc/FillerMachine_3_CompleteMachine/blob/faa6b5c47aa4a2aa2e80a7cdb6274ee35bfe7acc/FillerMachine/PLC/FLM/FBs/FB_FLM_StateMachine.TcPOU) | 19aa8e (70,73) |
| [damoreluc/Punzonatrice_MSF_Efficace](https://github.com/damoreluc/Punzonatrice_MSF_Efficace/blob/dfcd4fc1e9f0abb07a168b750ed7ff5988856f8a/Punzonatrice_MSF_Efficace/Punzonatrice_MSF_Efficace/POUs/StateMachine/FB/FB_FSM.TcPOU) | 57fef9 (83,87) |
| [gione100/SCR_2ndGen](https://github.com/gione100/SCR_2ndGen/blob/1bd33fcf2b314efe876ffb9adae9517ffea653a9/NoNOx/POUs/CMN_Basic_Library/CheckRising.st) | f90c90 (15,16) |
| [GuidoBaetsen/Afweegsysteem](https://github.com/GuidoBaetsen/Afweegsysteem/blob/3d4d6cd8262503c801e1a943db63c608142c4997/Afweegstation/TwinCAT_Times_Example_V31/POUs/FB_DcTimeDifference.TcPOU) | 2e053c (30,31) |
| [hoon106033/Base_PlcHmiv02](https://github.com/hoon106033/Base_PlcHmiv02/blob/058bbaa2ddbd1e5009eae97c75b98b60bd20d377/Name/POUs/99_FB/fbAlarm.TcPOU) | 964fa2 (29,32) |
| [jakefreese/RPI_Sequent_BAS_Water_well_controller](https://github.com/jakefreese/RPI_Sequent_BAS_Water_well_controller/blob/f57856e9cbb7e38d25186e80d2425c331ad7c71d/09112025.st) | 4a435f (61,88)、689287 (61,88,89) |
| [jakefreese/RPI_Sequent_BAS_Water_well_controller](https://github.com/jakefreese/RPI_Sequent_BAS_Water_well_controller/blob/f57856e9cbb7e38d25186e80d2425c331ad7c71d/WC07252025.st) | 485c13 (55,82)、c6549c (55,82,83) |
| [jakefreese/RPI_Sequent_BAS_Water_well_controller](https://github.com/jakefreese/RPI_Sequent_BAS_Water_well_controller/blob/f57856e9cbb7e38d25186e80d2425c331ad7c71d/WC072520251.st) | e9eef5 (61,88)、6c6361 (61,88,89) |
| [kartz404/plc-height-sorting-cell](https://github.com/kartz404/plc-height-sorting-cell/blob/8624162202a0bc46f752ce68e5eb9414b11d404f/src/FB_HeightClassifier.st) | 76041b (22,23,24)、4c41d6 (22,24)、65d4d8 (23,24)、cb78c7 (22,25) |
| [kartz404/plc-height-sorting-cell](https://github.com/kartz404/plc-height-sorting-cell/blob/8624162202a0bc46f752ce68e5eb9414b11d404f/src/PRG_Main.st) | 2d417d (143,144) |
| [klaus-liebler/rto5s](https://github.com/klaus-liebler/rto5s/blob/7f06752ab67ebef6dbb0c17cf25bd2a02e5bdba4/apps/plcbench/program.st) | df4df9 (5,7)、7156b8 (5,7) |
| [LeventSA/Hedeby.Net](https://github.com/LeventSA/Hedeby.Net/blob/0200fbbfd3c8fa02d4db128df17a005466fa54d0/Modbus%20TCPIP%20for%20SIMOTION/ModbusTCPClient.st) | de8696 (30,33) |
| [PawelNagorzanski/sp_proj](https://github.com/PawelNagorzanski/sp_proj/blob/8071b107f7a0b5389702d28dc6013a7ca0036729/z%20pendrive/pendrive/PrzejazdKolejowy_D300win.st) | 8d4d57 (232,233)、3b84de (236,237) |
| [Po-Yu-Chang/GM1](https://github.com/Po-Yu-Chang/GM1/blob/99788fe7992c19e88a332b2e465ae0cee9976ff6/Sourcecode/src/Device/Program_Configuration/Application/CCD/iStep_CCD_CAM.st) | 19f615 (120,121) |
| [Rongxuan-Zhou/AOI-sys-for-TI](https://github.com/Rongxuan-Zhou/AOI-sys-for-TI/blob/e68cd41047a9a95ee9174a29e933d848effb0536/src/plc/main_sequence.st) | 209126 (352,353,354)、55a2dc (352,354)、eb4fe9 (353,354) |
| [sferiani/Tc_Projects](https://github.com/sferiani/Tc_Projects/blob/b151161cb612e377d3d7361d092f0ae985b5a34a/m2_POU/Exercises_1/Exercises_1/Belsignaal_FD/POUs/MAIN.TcPOU) | 786a45 (34,42) |
| [siegzeon0079/open-loguito](https://github.com/siegzeon0079/open-loguito/blob/d44f5f547620050244854f179d1262d29380f7a1/web/demos/pump_control_fbd.st) | 59df72 (15,17) |
| [SteinemannDPE-Polytype/CalmarProdDmax](https://github.com/SteinemannDPE-Polytype/CalmarProdDmax/blob/ad450b28e5b732577dadcbc6a35027c9bab79e84/POUs/Machine/ExhaustSystem/FB_ExhaustSystemPrint.TcPOU) | 21c56e (52,57) |
| [SteinemannDPE-Polytype/CalmarProdDmax](https://github.com/SteinemannDPE-Polytype/CalmarProdDmax/blob/ad450b28e5b732577dadcbc6a35027c9bab79e84/POUs/Print/DefGrid/FB_PythonInterface.TcPOU) | de4092 (76,77,78)、e07c74 (76,78)、7a9922 (77,78) |
| [sys-ris3/PLCHoney](https://github.com/sys-ris3/PLCHoney/blob/d4b560749bc0d8fe28f4e87d22ab6e02d7daf5b1/Boston%20Intersection%20Models/plc_template/webserver/example_st_files/modbus.st) | 2b5d20 (14,15) |
| [USI-FMAA/digital_casting_system_controller](https://github.com/USI-FMAA/digital_casting_system_controller/blob/8d5ef7a310f095c6b4aa4527e5ecef5a3a1a3092/plc/A061_DCS_ConcreteController_v1/DCSv1/POUs/P_Laptop_Operate.TcPOU) | 964fa2 (47,52) |
| [Vehshanaan/chartres-blue-theme](https://github.com/Vehshanaan/chartres-blue-theme/blob/3d0692ff707660acf17d9cdb48753ba103c6c044/demo/st-example.TcPOU) | 1e01c9 (114,115) |
