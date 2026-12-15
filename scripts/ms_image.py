# -*- coding: utf-8 -*-
"""魔搭 ModelScope API-Inference 文生图（默认 Qwen/Qwen-Image-2.1）

零第三方依赖，只用 Python 标准库，Python 3.8+ 可直接运行。

用法:
    python ms_image.py "提示词" [选项]

示例:
    python ms_image.py "一只戴宇航员头盔的橘猫，漂浮在太空，皮克斯风格"
    python ms_image.py "海边日落" --size 1664x928 --out sunset.png --dir ./out
    python ms_image.py "赛博朋克少女" --negative "模糊,低质量,变形" --seed 42 --json

Token 读取顺序:
    1. 环境变量 MODELSCOPE_TOKEN
    2. 技能包根目录的 config.json 里的 "token"
    3. 都没有 -> 报错退出（退出码 2）

退出码:
    0 成功  1 生图失败/超时  2 参数或 Token 错误  3 网络错误
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://api-inference.modelscope.cn"
DEFAULT_MODEL = "krea/Krea-2-Turbo"
DEFAULT_SIZE = "1152x1536"  # 竖版 3:4（实测精确 0.75）
SIZE_RE = re.compile(r"^\d{2,4}x\d{2,4}$")
SKILL_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- token / 配置
def load_config():
    cfg_path = SKILL_ROOT / "config.json"
    if cfg_path.is_file():
        try:
            return json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception as exc:  # 配置写坏了不该让生图直接崩，但要提示
            print(f"[warn] config.json 解析失败，已忽略: {exc}", file=sys.stderr)
    return {}


def get_token(cfg):
    token = (os.environ.get("MODELSCOPE_TOKEN") or cfg.get("token") or "").strip()
    if not token or token.startswith("在此填写"):
        print(
            "[error] 未找到 ModelScope Token。\n"
            "        请设置环境变量 MODELSCOPE_TOKEN，或编辑技能包根目录的 config.json 填入 token。\n"
            "        Token 获取地址: https://www.modelscope.cn/my/myaccesstoken",
            file=sys.stderr,
        )
        sys.exit(2)
    return token


# ---------------------------------------------------------------- HTTP 工具
def http_json(url, token, payload=None, extra_headers=None, timeout=60, retries=3):
    """带重试的 JSON 请求。payload 为 None 时发 GET。"""
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None

    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", "replace")[:500]
            except Exception:
                pass
            if exc.code in (400, 401, 403, 404):
                raise ApiError(exc.code, body) from exc
            last_err = exc  # 429 / 5xx 走重试
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
        if attempt < retries - 1:
            wait = 2 ** attempt * 2
            print(f"[warn] 请求失败（{last_err}），{wait}s 后重试…", file=sys.stderr)
            time.sleep(wait)
    raise NetworkError(f"网络请求连续失败: {last_err}")


class ApiError(Exception):
    def __init__(self, code, body):
        self.code = code
        self.body = body
        super().__init__(self.human())

    def human(self):
        hint = {
            400: "参数错误，检查 size 是否为 WxH（小写 x）、prompt 是否超 2000 字符",
            401: "Token 无效或已过期，去 https://www.modelscope.cn/my/myaccesstoken 重置",
            403: "Token 无权限，或账号未绑定阿里云账号 / 未实名认证（无免费额度）",
            404: "模型 ID 不存在，检查 model 参数",
        }.get(self.code, "接口返回异常")
        return f"HTTP {self.code}: {hint}\n        响应: {self.body}"


class NetworkError(Exception):
    pass


# ---------------------------------------------------------------- 生图主流程
def build_payload(args):
    payload = {"model": args.model, "prompt": args.prompt}
    if args.negative:
        payload["negative_prompt"] = args.negative
    if args.size:
        payload["size"] = args.size
    if args.seed is not None:
        payload["seed"] = args.seed
    if args.steps is not None:
        payload["steps"] = args.steps
    if args.guidance is not None:
        payload["guidance"] = args.guidance
    return payload


def generate(args, token):
    """提交任务并轮询，返回 (图片URL, 任务ID, 耗时秒)"""
    t0 = time.time()
    resp = http_json(
        BASE + "/v1/images/generations",
        token,
        payload=build_payload(args),
        extra_headers={"X-ModelScope-Async-Mode": "true"},
    )
    # 少数情况提交后直接带结果，无需轮询
    if resp.get("output_images"):
        return resp["output_images"][0], resp.get("task_id", ""), round(time.time() - t0, 1)

    task_id = resp.get("task_id")
    if not task_id:
        raise ApiError(400, json.dumps(resp, ensure_ascii=False)[:500])

    deadline = time.time() + args.timeout
    while time.time() < deadline:
        st = http_json(
            f"{BASE}/v1/tasks/{task_id}",
            token,
            extra_headers={"X-ModelScope-Task-Type": "image_generation"},
        )
        status = st.get("task_status")
        if status == "SUCCEED":
            images = st.get("output_images") or []
            if not images:
                raise ApiError(400, "任务成功但没有返回图片: " + json.dumps(st, ensure_ascii=False)[:300])
            return images[0], task_id, round(time.time() - t0, 1)
        if status == "FAILED":
            raise ApiError(400, "任务失败: " + json.dumps(st, ensure_ascii=False)[:500])
        time.sleep(args.poll_interval)
    raise TimeoutError(f"生图超时（>{args.timeout}s），task_id={task_id}")


def download(url, out_path, timeout=120):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        data = resp.read()
    out_path.write_bytes(data)
    return len(data)


# ---------------------------------------------------------------- CLI
def parse_args():
    p = argparse.ArgumentParser(
        description="魔搭 ModelScope 免费文生图（默认 Qwen/Qwen-Image-2.1）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("prompt", help="正向提示词，中英文均可，< 2000 字符")
    p.add_argument("--out", help="输出文件名，默认 img_<时间戳>.png")
    p.add_argument("--dir", default=".", help="输出目录，默认当前目录")
    p.add_argument("--size", default=DEFAULT_SIZE, help=f"分辨率 WxH（小写 x），默认 {DEFAULT_SIZE}")
    p.add_argument("--negative", help="负向提示词，< 2000 字符")
    p.add_argument("--seed", type=int, help="随机种子 [0, 2^31-1]，同种子同提示词结果可复现")
    p.add_argument("--steps", type=int, help="采样步数 [1, 100]")
    p.add_argument("--guidance", type=float, help="提示词引导系数 [1.5, 20]")
    p.add_argument("--model", help=f"模型 ID，默认 {DEFAULT_MODEL}")
    p.add_argument("--timeout", type=int, default=300, help="轮询总超时秒数，默认 300")
    p.add_argument("--poll-interval", type=int, default=5, help="轮询间隔秒数，默认 5")
    p.add_argument("--no-download", action="store_true", help="只打印图片 URL，不下载（链接会过期）")
    p.add_argument("--json", action="store_true", help="以 JSON 输出结果，便于程序解析")
    return p.parse_args()


def main():
    args = parse_args()
    cfg = load_config()
    args.model = args.model or cfg.get("model") or DEFAULT_MODEL
    if not args.size:
        args.size = cfg.get("size") or DEFAULT_SIZE

    if not SIZE_RE.match(args.size):
        print(
            f"[error] 尺寸格式错误: {args.size!r}。必须是 WxH 且用小写 x，例如 1328x1328、1152x2048；"
            "用 * 分隔（如 1024*1024）会报错。",
            file=sys.stderr,
        )
        return 2
    if len(args.prompt) >= 2000:
        print("[error] 提示词超过 2000 字符，请精简。", file=sys.stderr)
        return 2

    token = get_token(cfg)
    if not args.json:
        print(f"模型: {args.model}\n尺寸: {args.size}\n提示词: {args.prompt}", file=sys.stderr)

    try:
        url, task_id, elapsed = generate(args, token)
    except ApiError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    except NetworkError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 3
    except TimeoutError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    result = {"ok": True, "url": url, "task_id": task_id, "seconds": elapsed,
              "model": args.model, "size": args.size, "prompt": args.prompt}

    if not args.no_download:
        out_name = args.out or f"img_{int(time.time())}.png"
        out_path = Path(args.dir).expanduser().resolve() / out_name
        try:
            size_kb = round(download(url, out_path) / 1024, 1)
        except Exception as exc:
            print(f"[error] 图片下载失败: {exc}\n        临时链接（可能已过期）: {url}", file=sys.stderr)
            return 3
        result["path"] = str(out_path)
        result["bytes_kb"] = size_kb
        if not args.json:
            print(f"已保存: {out_path}  ({size_kb} KB, 耗时 {elapsed}s)", file=sys.stderr)

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result.get("path") or url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
