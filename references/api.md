# ModelScope API-Inference 生图接口参考

只在需要排查报错、换模型或调参时读本文件，日常调用看 `SKILL.md` 即可。

## 端点

| 用途 | 方法 | 路径 |
|---|---|---|
| 提交生图任务 | POST | `https://api-inference.modelscope.cn/v1/images/generations` |
| 查询任务状态 | GET | `https://api-inference.modelscope.cn/v1/tasks/{task_id}` |

请求头：

```
Authorization: Bearer <token>
Content-Type: application/json
X-ModelScope-Async-Mode: true          # 仅提交任务时
X-ModelScope-Task-Type: image_generation  # 仅查询任务时
```

## 请求体参数

| 参数 | 类型 | 必填 | 默认 | 取值范围 |
|---|---|---|---|---|
| `model` | string | 是 | — | ModelScope 模型 ID，如 `krea/Krea-2-Turbo` |
| `prompt` | string | 是 | — | < 2000 字符，中英文均可 |
| `negative_prompt` | string | 否 | — | < 2000 字符 |
| `size` | string | 否 | `1024x1024` | `WxH`，**必须小写 x**，上限随模型分档 |
| `seed` | int | 否 | 随机 | [0, 2³¹−1] |
| `steps` | int | 否 | 30~50 | [1, 100] |
| `guidance` | float | 否 | 3.5~4.0 | [1.5, 20] |
| `loras` | string / dict | 否 | — | 单个写 `"模型ID"`；多个写 `{"ID": 0.6, "ID2": 0.4}`，最多 6 个，权重和 = 1.0 |
| `image_url` | string / array | 否 | — | 仅图片编辑模型；公网 URL 或 `data:image/png;base64,...` |

注意：**没有 `n` 参数，一次只出一张图**。要多张就多次调用。

## 响应

提交后通常返回：

```json
{ "task_id": "xxxx", "task_status": "PENDING" }
```

查询返回：

```json
{ "task_status": "SUCCEED", "output_images": ["https://.../xxx.png"] }
```

`task_status` 取值：`PENDING` / `RUNNING` / `SUCCEED` / `FAILED`。
`output_images` 里的链接是**临时 OSS 链接，会过期**，必须生成后立即下载。

## 常用尺寸

接口按你给的 `WxH` 原样出图，**不会自动吸附到标准比例**，所以想要精确比例必须自己算对。
建议宽高都取 **64 的倍数**（Krea 2 / Qwen-Image 都吃这个约束）。

已实测可用（`krea/Krea-2-Turbo`）：

| 比例 | 尺寸 | 实际比例 |
|---|---|---|
| **3:4 竖（默认）** | `1152x1536` | 0.7500 ✅ 精确 |
| 1:1 | `1024x1024` | 1.0000 |
| 3:4 竖（Qwen 档位） | `1140x1472` | 0.7745 ⚠️ **不是**精确 3:4 |

未实测、建议自行验证的常用比例：16:9 横 `1536x864`｜9:16 竖 `864x1536`｜2:3 竖 `1024x1536`｜4:3 横 `1536x1152`｜长竖版 `1152x2048`。

Qwen-Image 系列的原生档位（供参考）：1:1 `1328x1328`｜16:9 `1664x928`｜9:16 `928x1664`｜4:3 `1472x1140`｜3:4 `1140x1472`｜3:2 `1584x1056`｜2:3 `1056x1584`。

## 常见错误

| 现象 | 原因 | 处理 |
|---|---|---|
| HTTP 400 | 参数错误 | 检查 size 是否小写 x、prompt 是否超长 |
| HTTP 401 | Token 无效/过期 | 去 https://www.modelscope.cn/my/myaccesstoken 重置 |
| HTTP 403 | 未绑定阿里云账号或未实名认证 | 绑定并实名后才有免费额度 |
| HTTP 429 | 额度用尽或限流 | 等自然日恢复，或降低并发 |
| 一直 PENDING/RUNNING | 排队中 | 加大 `--timeout`，脚本默认 300s |

## 额度

- 绑定阿里云账号 + 实名认证后，约 **250 次/天**，按自然日恢复
- **仅限非商业用途**，商用需付费版
- 单张图通常几秒到几十秒

## 可选模型

同一个接口换 `model` 即可调用 AIGC 专区的其他模型（含大量衍生 LoRA）：

- **`krea/Krea-2-Turbo`** — 本技能包默认。Krea 2 蒸馏版，30.2B，txt2img，英文提示词效果更好；官方本地推理用 `steps=8`、`cfg=0.0`，走 API 时**不传 steps/guidance 即可**，别乱加引导系数。
- `krea/Krea-2-Raw` — Krea 2 基础版，未蒸馏
- `Qwen/Qwen-Image-2.1` — 通义千问文生图，中文提示词友好
- `Qwen/Qwen-Image` — Qwen-Image 基础版
- `Qwen/Qwen-Image-Edit-2509` — 图片编辑（需 `image_url`）
- `MoYouuu/MYHuman-QWen`、`Liudef/XB_KREA_2_TURBO_QX` 等 LoRA 模型 — 平台自动加载所需基座

模型列表：https://modelscope.cn/aigc/models
模型页：https://www.modelscope.cn/models/krea/Krea-2-Turbo
