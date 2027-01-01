# Exp132 · 第四批提取

[文件和来源](extraction/files.jsonl.gz) · [接线](extraction/templates.jsonl.gz) · [未支持](extraction/not_parsed.jsonl.gz) · [启动失败](startup_failure.txt) · [检查](checks.txt)

取齐 159 份公开文件。第一次启动时局部列表遮蔽了读取既有模板的同名函数，在读取首份候选前终止。改名并补充启动测试后使用相同清单和解析逻辑重跑。2/104 个仓库、2/159 份文件提取到 6 个模板。含 5 个命名参数模板，2 个三块结构，4 个新拓扑均出自同一文件。14 个边界端口中 7 个有输入声明。
