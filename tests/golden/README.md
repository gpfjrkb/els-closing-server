# golden

录制回放的 golden 场景。

每个场景一个目录：

```
tests/golden/<场景名>/
├─ requests.jsonl      # 归一化后的请求帧
├─ responses.jsonl     # 归一化后的出站帧
└─ meta.json           # 客户端版本、服务端基线、允许变化的字段
```

大体积录音放资产清单，不直接提交。
