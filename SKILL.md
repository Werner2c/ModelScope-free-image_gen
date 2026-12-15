---
name: image_gen
description: 用魔搭 ModelScope API-Inference 免费生成图片（默认 krea/Krea-2-Turbo 文生图）。当用户要求"画一张图""生成图片""生图""做个封面/插画/头像/海报配图"，或明确提到魔搭、ModelScope、Krea、Qwen-Image 时使用。无需本地显卡，纯 HTTP 调用，生成后自动下载到本地并返回文件路径。使用前需自行配置 ModelScope Token（环境变量 MODELSCOPE_TOKEN 或 config.json 的 token 字段），技能包不内置 Token。
---

# 魔搭免费生图（image_gen）

## 概述

通过魔搭社区（ModelScope）API-Inference 调用 **krea/Krea-2-Turbo** 生成图片。
绑定实名认证阿里云账号后每天约 250 次免费额度（限非商业用途），无需付费、无需本地显卡。

脚本 `scripts/ms_image.py` **只用 Python 标准库**（Python 3.8+），不需要 pip 安装任何依赖。

> **使用前必读：** 本技能包**不包含任何 API Token**。`config.json` 的 `token` 字段仅为占位符，需要你填写自己的 ModelScope Token，或设置环境变量 `MODELSCOPE_TOKEN`。请不要把自己的 Token 提交到公开仓库。

## 首次使用配置

1. 到 https://www.modelscope.cn/my/myaccesstoken 获取自己的 Token。
2. 任选一种方式配置：
   - 设置环境变量 `MODELSCOPE_TOKEN`（推荐，不落盘）；
   - 或编辑技能包根目录的 `config.json`，把 `token` 的占位符替换成你的 Token。
3. 未配置时脚本会以退出码 2 提示，不会发起任何请求。

## 默认值

| 项 | 默认 |
|---|---|
| 模型 | `krea/Krea-2-Turbo` |
| 尺寸 | `1152x1536`（竖版 3:4，实测输出精确 0.75） |

改默认值：编辑 `config.json` 的 `model` / `size`，或命令行传 `--model` / `--size` 覆盖。

## 快速开始

```bash
python <技能目录>/scripts/ms_image.py "提示词" --dir <输出目录>
```

成功时标准输出只有一行：**图片的绝对路径**。直接把这个路径告诉用户即可。

常用例子：

```bash
# 最简：默认 krea/Krea-2-Turbo + 1152x1536 竖版 3:4，存到当前目录
python scripts/ms_image.py "一只戴着宇航员头盔的橘猫漂浮在太空中，皮克斯风格"

# 指定尺寸、文件名、输出目录
python scripts/ms_image.py "海边日落，电影感" --size 1536x2048 --out sunset.png --dir ./output

# 负向提示词 + 固定种子
python scripts/ms_image.py "对镜自拍的女生，自然光，手机拍摄质感" --negative "模糊,低质量,变形" --seed 42

# 需要程序解析结果时，用 JSON 输出
python scripts/ms_image.py "赛博朋克城市夜景" --json
```

## 参数

| 参数 | 说明 | 默认 |
|---|---|---|
| `prompt`（必填） | 正向提示词，中英文均可，< 2000 字符 | — |
| `--size` | 分辨率 `WxH`，**必须小写 x** | `1152x1536` |
| `--out` | 输出文件名 | `img_<时间戳>.png` |
| `--dir` | 输出目录，不存在会自动创建 | 当前目录 |
| `--negative` | 负向提示词 | 无 |
| `--seed` | 随机种子 [0, 2³¹-1]，可复现 | 随机 |
| `--steps` | 采样步数 [1, 100] | 模型默认 |
| `--guidance` | 引导系数 [1.5, 20] | 模型默认 |
| `--model` | 模型 ID，可换其他 AIGC 模型 | `krea/Krea-2-Turbo` |
| `--timeout` | 轮询总超时（秒） | `300` |
| `--poll-interval` | 轮询间隔（秒） | `5` |
| `--no-download` | 只输出图片 URL，不下载 | 关 |
| `--json` | 结果以 JSON 输出 | 关 |

尺寸建议（宽高都取 64 的倍数最稳）：3:4 竖 `1152x1536`（默认）｜1:1 `1024x1024`｜16:9 横 `1536x864`｜9:16 竖 `864x1536`｜2:3 竖 `1024x1536`。完整列表见 `references/api.md`。

## 工作流程

1. 把用户需求改写成一段**具体的中文提示词**（主体 + 场景 + 光线 + 风格 + 构图）。
2. 尺寸默认就用 `1152x1536`（竖版 3:4）；要横图或方图再显式传 `--size`。
3. 跑脚本，等它输出保存路径。
4. 把路径告诉用户；如需多张，改提示词或换 seed 再跑几次（接口一次只出一张）。

## 提示词技巧

- **中文提示词效果好**，描述越具体越好。
- 人像避免直接写"胖""微胖""肥"，模型会往夸张方向跑；改用"丰腴""凹凸有致""曲线明显""脸颊饱满但脸型小巧"。
- 想要照片真实感：明确写"对镜自拍""手机拍摄质感""自然光线""竖版构图"。
- 想要稳定风格：加"皮克斯风格""吉卜力风格""胶片质感"等风格词。
- 固定 `--seed` + 同一提示词可复现同一张图，微调提示词时用来保持一致性。

## 关键约束（踩坑记录）

- **尺寸必须小写 x**：`1328x1328` 正确，`1024*1024`、`1328X1328` 都会报错。
- **图片链接会过期**：接口返回的是临时 OSS 链接，脚本已内置"生成后立即下载"，不要把链接当最终结果给用户。
- **一次只出一张**：接口没有 `n` 参数，要多张就多跑几次。
- **不要并发刷接口**：容易触发 429 限流，也浪费每日额度。

## Token 管理

读取顺序：环境变量 `MODELSCOPE_TOKEN` > 技能包根目录 `config.json` 的 `token` 字段。

- Token 获取/重置：https://www.modelscope.cn/my/myaccesstoken
- 换 token：改 `config.json`，或设置环境变量 `MODELSCOPE_TOKEN`。
- `config.json` 里的 `token` 字段默认是占位符，**本仓库不提供可用 Token**；分享或提交技能包前请确认该字段不含真实 Token。

## 报错对照

| 退出码 | 含义 | 处理 |
|---|---|---|
| 0 | 成功 | — |
| 1 | 生图失败或超时 | 看 stderr 里的接口返回；超时可加大 `--timeout` |
| 2 | 参数或 Token 错误 | 检查 size 格式、提示词长度、token 是否填好 |
| 3 | 网络错误 | 检查网络后重试，脚本已内置 3 次重试 |

常见 HTTP 错误：401 = token 失效；403 = 未绑定阿里云账号/未实名；429 = 额度用尽或限流；400 = 参数错误。

## 资源

- `scripts/ms_image.py` — 生图主脚本（提交、轮询、下载），可直接执行，无需读入上下文。
- `config.json` — token、默认模型、默认尺寸。
- `references/api.md` — 接口端点、完整参数表、尺寸表、错误码、可选模型清单。排查问题或换模型时再读。
