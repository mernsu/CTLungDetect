import os
import sys
import glob
import numpy as np
import torch
import matplotlib.pyplot as plt
import matplotlib
import random

# Windows 终端强制 UTF-8 编码，解决中文和 emoji 输出乱码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from model_seg.attention_unet import AttentionUNet

# --- 配置中文字体支持 ---
# Windows 系统常用中文字体，按优先级尝试
_chinese_fonts = ["Microsoft YaHei", "SimHei", "KaiTi", "FangSong", "SimSun"]
for _font in _chinese_fonts:
    try:
        matplotlib.font_manager.findfont(_font, fallback_to_default=False)
        plt.rcParams["font.sans-serif"] = [_font, "DejaVu Sans"]
        plt.rcParams["axes.unicode_minus"] = False  # 防止负号显示为方块
        print(f"✅ 中文字体已设置为: {_font}")
        break
    except Exception:
        continue
else:
    print("⚠️ 未找到中文字体，标题可能显示为乱码")


def visualize_prediction(indices: list = None, num_samples: int = 3):
    """横向并排对比多张切片：原图 | 医生标注 | AI预测
    Args:
        indices: 指定要展示的索引列表，为 None 则随机抽取 num_samples 张
        num_samples: 随机模式下的抽取数量
    """
    print(f"🔍 正在唤醒 AI 大脑并加载测试数据...")

    image_paths = sorted(glob.glob("dataset/train_2d/images/*_img.npy"))
    mask_paths = sorted(glob.glob("dataset/train_2d/masks/*_mask.npy"))

    if not image_paths:
        print("❌ 找不到图像，请检查 dataset/train_2d/ 路径！")
        return

    # 打印全部可用索引及文件名，方便挑选
    print(f"\n📋 共 {len(image_paths)} 张切片可用：")
    for i, p in enumerate(image_paths):
        name = os.path.basename(p).replace("_img.npy", "")
        print(f"  [{i:3d}] {name}")

    if indices is None:
        indices = random.sample(range(len(image_paths)), num_samples)

    print(f"\n🎯 本次展示索引 {indices} 的 {len(indices)} 张切片")

    # 加载模型（只加载一次）
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = AttentionUNet(img_ch=1, output_ch=1).to(device)
    weight_path = "model_seg/weights/best_unet_model.pth"
    model.load_state_dict(torch.load(weight_path, map_location=device))
    model.eval()

    # 创建画布：num_samples 行 × 3 列
    fig, axes = plt.subplots(num_samples, 3, figsize=(15, 5 * num_samples))

    for row, idx in enumerate(indices):
        img_path = image_paths[idx]
        mask_path = mask_paths[idx]

        # 读取数据
        img_np = np.load(img_path).astype(np.float32)
        mask_np = np.load(mask_path).astype(np.float32)

        # 预测
        img_tensor = torch.from_numpy(img_np).unsqueeze(0).unsqueeze(0).to(device)
        with torch.no_grad():
            pred_tensor = model(img_tensor)
        pred_np = pred_tensor.cpu().numpy()[0, 0, :, :]
        pred_binary = (pred_np > 0.5).astype(np.float32)

        # 第 1 列：原始 CT
        ax = axes[row, 0] if num_samples > 1 else axes[0]
        ax.imshow(img_np, cmap="gray")
        ax.set_title("原始CT图像", fontsize=12)
        ax.axis("off")

        # 第 2 列：医生手工标注
        ax = axes[row, 1] if num_samples > 1 else axes[1]
        ax.imshow(mask_np, cmap="gray")
        ax.set_title("医生手工标注", fontsize=12)
        ax.axis("off")

        # 第 3 列：AI 预测
        ax = axes[row, 2] if num_samples > 1 else axes[2]
        ax.imshow(pred_binary, cmap="gray")
        ax.set_title("AI预测结果", fontsize=12)
        ax.axis("off")

    plt.tight_layout()

    save_path = "prediction_result.png"
    plt.savefig(save_path, bbox_inches="tight", dpi=300)
    print(f"🎉 预测完成！结果已高清保存为: {save_path}")
    print("👉 请在左侧文件浏览器中双击打开该图片查看效果！")


if __name__ == "__main__":
    # 保留 247, 105，第三个随机换一个
    import random as _random
    used = {247, 105}
    available = [i for i in range(368) if i not in used]
    new_idx = _random.choice(available)
    visualize_prediction(indices=[247, 105, new_idx])