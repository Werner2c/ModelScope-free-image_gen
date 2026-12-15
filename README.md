# image_gen — 魔搭 ModelScope 免费文生图技能

用魔搭（ModelScope）API-Inference 调用 **krea/Krea-2-Turbo** 生成图片的技能包。
纯 Python 标准库实现，无需本地显卡、无需安装第三方依赖（Python 3.8+）。

## 功能

- **文生图**：默认 `krea/Krea-2-Turbo`，默认尺寸 `1152x1536`（竖版 3:4，64 的倍数）。
- **异步任务**：提交任务 → 轮询状态 → 生成完成后自动下载到本地，返回图片绝对路径。
- **常用参数**：`--size` 尺寸、`--out` 文件名、`--dir` 输出目录、`--negative` 负向提示词、
  `--seed` 随机种子、`--steps` 采样步数、`--guidance` 引导系数、`--model` 切换模型。
- **输出方式**：默认标准输出只有一行图片路径；`--json` 输出结构化结果；
  `--no-download` 只返回临时图片 URL（会过期）。
- **可复现**：同一提示词 + 同一 `--seed` 可复现相近结果。
- **换模型**：通过 `--model` 或 `config.json` 切换 ModelScope AIGC 模型（详见 `references/api.md`）。

## 快速开始

```bash
python scripts/ms_image.py "一只戴着宇航员头盔的橘猫漂浮在太空中，皮克斯风格"
```

成功时输出图片保存路径。

## 配置 Token（必读）

本仓库**不包含任何 API Token**，`config.json` 中的 `token` 只是占位符。

1. 到 <https://www.modelscope.cn/my/myaccesstoken> 获取自己的 Token。
2. 任选一种方式配置（优先级：环境变量 > config.json）：
   - 设置环境变量 `MODELSCOPE_TOKEN`（推荐）；
   - 编辑 `config.json`，把 `token` 占位符替换成你的 Token。
3. 未配置时脚本以退出码 2 提示，不会发起任何请求。

> 安全提示：`config.json` 带真实 Token 时请勿提交到公开仓库；分享前请清空该字段。

## 使用条件

需要绑定实名认证阿里云账号，ModelScope 提供约 250 次/天的免费额度，仅限非商业用途。
模型与额度以 ModelScope 官方页面为准：<https://modelscope.cn/aigc/models>

## 目录结构

```
image_gen/
├── SKILL.md              技能说明（供 Agent 读取）
├── config.json           默认模型、尺寸、Token 占位符
├── README.md             本文件
├── references/api.md     API 端点、参数、尺寸表、错误码、可选模型
└── scripts/ms_image.py   生图主脚本
```

## 退出码

| 退出码 | 含义 |
|---|---|
| 0 | 成功 |
| 1 | 生图失败或超时 |
| 2 | 参数或 Token 错误 |
| 3 | 网络错误 |
