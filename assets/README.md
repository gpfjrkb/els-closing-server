# assets

本地资产缓存，**不进入 git**（`README.md` 与 `manifest.example.json` 除外）。

`manifest.json` 格式：

```json
{
  "version": 1,
  "source": "v315 release archive",
  "entries": [
    {
      "path": "els_server/data/example.json",
      "size": 12345,
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  ]
}
```

拉取脚本必须逐项校验 size 与 sha256；任何一项不符就中止，不要边验边装。
