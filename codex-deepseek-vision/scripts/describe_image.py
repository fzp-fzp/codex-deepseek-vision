"""Codex 图片识别脚本 — 调用智谱 GLM-4V API 描述图片内容。
用法: python describe_image.py <图片路径> [可选提示词]
"""
import sys, base64, json, os
from urllib import request, error

API_KEY = os.environ.get("ZHIPU_API_KEY", "<your-zhipu-api-key>")
API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
MODEL_LIST = ["GLM-4.6V-Flash", "glm-4v", "GLM-4V-Plus"]


def describe_image(image_path: str, prompt: str | None = None) -> str:
    if not os.path.exists(image_path):
        return f"错误: 文件不存在 — {image_path}"

    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    ext = image_path.rsplit(".", 1)[-1].lower()
    mime_map = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "gif": "gif", "webp": "webp"}
    mime = f"image/{mime_map.get(ext, 'jpeg')}"

    user_prompt = prompt or (
        "请识别这张图片中的角色，包括：角色名称、出自哪部作品/游戏/动漫，"
        "以及角色的身份和特点。如果图片不是角色而是一般场景或物体，则详细描述图片内容。"
    )

    last_error = None
    for model in MODEL_LIST:
        try:
            body = json.dumps({
                "model": model,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }],
            }).encode()

            req = request.Request(API_URL, data=body, headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
            })

            resp = json.loads(request.urlopen(req, timeout=30).read())
            result = resp["choices"][0]["message"]["content"]

            if model != MODEL_LIST[0]:
                return f"[已自动切换至 {model}]\n{result}"
            return result

        except error.HTTPError as e:
            if e.code in (429, 500, 502, 503):
                last_error = f"模型 {model} 不可用 (HTTP {e.code})"
                continue
            raise
        except Exception as e:
            last_error = f"模型 {model} 请求失败: {e}"
            continue

    return f"错误: 所有模型均不可用 — {last_error}"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python describe_image.py <图片路径> [提示词]")
        sys.exit(1)
    print(describe_image(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
