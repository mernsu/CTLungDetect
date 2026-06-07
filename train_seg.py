import os
import glob
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
import albumentations as A
import matplotlib.pyplot as plt
from datetime import datetime

from model_seg.attention_unet import AttentionUNet


class DiceBCELoss(nn.Module):
    def __init__(self, weight=None, size_average=True):
        super(DiceBCELoss, self).__init__()

    def forward(self, inputs, targets, smooth=1):

        inputs = inputs.view(-1)
        targets = targets.view(-1)

        # 计算交集 (只有同时为1的地方相乘才不为0)
        intersection = (inputs * targets).sum()
        dice_loss = 1 - (2. * intersection + smooth) / (inputs.sum() + targets.sum() + smooth)

        # 结合传统的 BCE Loss
        BCE = nn.BCELoss()(inputs, targets)
        Dice_BCE = BCE + dice_loss

        return Dice_BCE


def calculate_dice(pred, target, smooth=1e-6):
    """计算 Dice 系数 (F1-score 的分割版本，值越接近1越好)"""
    pred_flat = pred.view(-1)
    target_flat = target.view(-1)
    intersection = (pred_flat * target_flat).sum()
    return (2.0 * intersection + smooth) / (pred_flat.sum() + target_flat.sum() + smooth)


def evaluate_model(model, dataloader, criterion, device):
    """在验证集上评估模型，返回 (avg_loss, avg_dice)"""
    model.eval()
    total_loss = 0.0
    total_dice = 0.0
    n_batches = 0

    with torch.no_grad():
        for images, masks in dataloader:
            images = images.to(device)
            masks = masks.to(device)

            outputs = model(images)
            loss = criterion(outputs, masks)

            pred_binary = (outputs > 0.5).float()
            dice = calculate_dice(pred_binary, masks)

            total_loss += loss.item()
            total_dice += dice.item()
            n_batches += 1

    model.train()
    if n_batches == 0:
        return 0.0, 0.0
    return total_loss / n_batches, total_dice / n_batches


# ================= 1. 定义数据集加载器 (加入数据增强) =================
class LUNADataset(Dataset):
    def __init__(self, image_dir, mask_dir, is_train=True):
        self.image_paths = sorted(glob.glob(os.path.join(image_dir, "*_img.npy")))
        self.mask_paths = sorted(glob.glob(os.path.join(mask_dir, "*_mask.npy")))
        assert len(self.image_paths) == len(self.mask_paths), "图片和Mask的数量不一致！"

        self.is_train = is_train

        if self.is_train:
            self.transform = A.Compose([
                A.HorizontalFlip(p=0.5),
                A.VerticalFlip(p=0.5),
                A.RandomRotate90(p=0.5),
                A.ShiftScaleRotate(shift_limit=0.0625, scale_limit=0.1, rotate_limit=45, p=0.5),
                A.ElasticTransform(alpha=1, sigma=50, p=0.2),  # 删除了 alpha_affine 修复警告
                A.GaussNoise(var_limit=(10.0, 50.0), p=0.2),
            ])
        else:
            self.transform = None

    def __len__(self):
        return len(self.image_paths)

    def __getitem__(self, idx):
        # 强制转换为 float32 格式
        img = np.load(self.image_paths[idx]).astype(np.float32)
        mask = np.load(self.mask_paths[idx]).astype(np.float32)

        # 让图片和 Mask 同步发生形变
        if self.is_train and self.transform is not None:
            augmented = self.transform(image=img, mask=mask)
            img = augmented['image']
            mask = augmented['mask']

        # 转换为 PyTorch 需要的格式 (1, H, W)
        img_tensor = torch.from_numpy(img).float().unsqueeze(0)
        mask_tensor = torch.from_numpy(mask).float().unsqueeze(0)

        return img_tensor, mask_tensor



# ================= 2. 训练主函数 =================
def train_model():
    print("🚀 准备开始训练 Attention U-Net...")

    # --- 各种路径和超参数配置 ---
    train_image_dir = r"dataset/train_2d/images"
    train_mask_dir = r"dataset/train_2d/masks"

    batch_size = 2  # 每次喂给模型几张图 (显存小就填2或4，服务器上可以填8或16)
    epochs = 100  # 训练总轮数
    learning_rate = 3e-4

    # 自动检测是否可以使用 GPU 算力
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"🖥️ 当前使用的计算设备: {device}")

    # --- 准备数据 ---
    try:
        full_dataset = LUNADataset(train_image_dir, train_mask_dir, is_train=True)
        print(f"📦 成功加载数据集，共 {len(full_dataset)} 张切片。")
    except AssertionError as e:
        print(f"❌ 数据加载失败: {e}")
        return

    # 按 80/20 随机划分训练集 / 验证集
    n_total = len(full_dataset)
    n_val = max(1, int(n_total * 0.2))
    n_train = n_total - n_val
    train_subset, val_subset = torch.utils.data.random_split(
        full_dataset, [n_train, n_val],
        generator=torch.Generator().manual_seed(42)
    )
    print(f"📊 训练集 {n_train} 张 | 验证集 {n_val} 张")

    # 验证集不开启数据增强，新建 dataset 避免 transform 逻辑错误
    val_dataset = LUNADataset(train_image_dir, train_mask_dir, is_train=False)
    val_indices = val_subset.indices
    val_dataset.image_paths = [full_dataset.image_paths[i] for i in val_indices]
    val_dataset.mask_paths = [full_dataset.mask_paths[i] for i in val_indices]
    print(f"✅ 验证集路径映射完成，共 {len(val_dataset)} 张切片。")

    train_loader = DataLoader(train_subset, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False)

    # --- 初始化模型、损失函数、优化器 ---
    model = AttentionUNet(img_ch=1, output_ch=1).to(device)

    #  Dice + BCE 混合损失
    criterion = DiceBCELoss()
    # Adam 优化器，负责更新权重
    optimizer = optim.Adam(model.parameters(), lr=learning_rate)

    # --- 开始训练循环 ---
    best_loss = float('inf')
    best_dice = 0.0
    train_losses, val_losses, val_dices = [], [], []

    print("\n" + "=" * 56)
    print(f"{'Epoch':<8} {'Train Loss':<14} {'Val Loss':<14} {'Val Dice':<14}")
    print("=" * 56)

    for epoch in range(epochs):
        model.train()
        running_loss = 0.0

        for batch_idx, (images, masks) in enumerate(train_loader):
            images = images.to(device)
            masks = masks.to(device)

            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, masks)
            loss.backward()
            optimizer.step()

            running_loss += loss.item()

        epoch_train_loss = running_loss / len(train_loader)
        train_losses.append(epoch_train_loss)

        # 验证
        epoch_val_loss, epoch_val_dice = evaluate_model(model, val_loader, criterion, device)
        val_losses.append(epoch_val_loss)
        val_dices.append(epoch_val_dice)

        print(f"{epoch+1:<8} {epoch_train_loss:<14.4f} {epoch_val_loss:<14.4f} {epoch_val_dice:<14.4f}")

        # 按验证 Dice 最高保存最佳模型
        if epoch_val_dice > best_dice:
            best_dice = epoch_val_dice
            best_loss = epoch_val_loss
            os.makedirs("model_seg/weights", exist_ok=True)
            torch.save(model.state_dict(), "model_seg/weights/best_unet_model.pth")
            print(f"   🌟 新最佳 Dice={best_dice:.4f}，已保存模型: best_unet_model.pth")

    print("=" * 56)
    print(f"🎉 训练完成！最佳 Val Dice: {best_dice:.4f} | Val Loss: {best_loss:.4f}")

    # ================= 3. 生成训练曲线图 =================
    _plot_training_curves(train_losses, val_losses, val_dices)
    print("📈 训练曲线图已保存为: training_curves.png")


def _plot_training_curves(train_losses, val_losses, val_dices):
    """绘制并保存训练过程曲线"""
    epochs_range = range(1, len(train_losses) + 1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # ---- 左图: Loss 曲线 ----
    ax1.plot(epochs_range, train_losses, 'b-', linewidth=1.5, label='Train Loss')
    ax1.plot(epochs_range, val_losses, 'r-', linewidth=1.5, label='Val Loss')
    ax1.set_xlabel('Epoch')
    ax1.set_ylabel('Loss')
    ax1.set_title('Training & Validation Loss')
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # 标记最低点
    if val_losses:
        min_idx = val_losses.index(min(val_losses))
        ax1.annotate(f'Best {val_losses[min_idx]:.4f}',
                    xy=(min_idx + 1, val_losses[min_idx]),
                    xytext=(min_idx + 1, val_losses[min_idx] + 0.05),
                    arrowprops=dict(arrowstyle='->', color='red'),
                    fontsize=9, color='red')

    # ---- 右图: Dice 曲线 ----
    ax2.plot(epochs_range, val_dices, 'g-', linewidth=1.5, label='Val Dice')
    ax2.set_xlabel('Epoch')
    ax2.set_ylabel('Dice Coefficient')
    ax2.set_title('Validation Dice Score')
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    # 标记最高点
    if val_dices:
        max_idx = val_dices.index(max(val_dices))
        ax2.annotate(f'Best {val_dices[max_idx]:.4f}',
                    xy=(max_idx + 1, val_dices[max_idx]),
                    xytext=(max_idx + 1, val_dices[max_idx] - 0.05),
                    arrowprops=dict(arrowstyle='->', color='darkgreen'),
                    fontsize=9, color='darkgreen')

    fig.suptitle(f'Attention U-Net Training Progress\n{datetime.now().strftime("%Y-%m-%d %H:%M")}',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig("training_curves.png", bbox_inches='tight', dpi=200)
    plt.close()

    print(f"   Train Loss 范围: [{min(train_losses):.4f}, {max(train_losses):.4f}]")
    print(f"   Val Loss   范围: [{min(val_losses):.4f}, {max(val_losses):.4f}]")
    print(f"   Val Dice   范围: [{min(val_dices):.4f}, {max(val_dices):.4f}]")


if __name__ == '__main__':
    train_model()