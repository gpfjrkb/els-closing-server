---
description: 运行项目完整检查（lint、格式、测试），汇总失败项与修复建议。
allowed-tools: Bash
---

运行：

```powershell
pwsh -NoProfile -File scripts/dev/check.ps1
```

然后：

1. 汇总 lint、格式、测试的结果。
2. 失败时给出文件、行号与最小修复建议。
3. 不自动修改代码，除非用户明确要求。
