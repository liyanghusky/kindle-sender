# 渡 · Kindle Sender

Ferry plain text to your Kindle — quietly.

一个纯本地的小工具：粘贴文本（或拖入 `.txt` / `.md`），自动识别章节、装订成 EPUB，然后通过你自己的邮箱发送到 Kindle 的 `@kindle.com` 接收地址。侘寂风界面，中英双语。

![wabi-sabi UI](app_preview.png)

## 使用

**方式一：直接运行**（无需 Python）

下载 [`Kindle-Sender.exe`](../../releases)，双击即可。

**方式二：Python 运行**

```
python app.py        # 浏览器打开 UI
python win_app.py    # 原生窗口（需要 pip install pywebview）
```

## 第一次使用 · 两步设置

1. **亚马逊侧** — 打开 [亚马逊「管理我的内容和设备」](https://www.amazon.com/hz/mycd/myx#/home/settings/payment) → 首选项 → 个人文档设置：
   - 查到你的 **`xxx@kindle.com`** 接收地址；
   - 把你的发信邮箱（如 Gmail）加入**已认可的发件人电子邮箱列表**。
2. **Google 侧** — [Google 账户 → 安全性 → 两步验证 → 应用专用密码](https://myaccount.google.com/apppasswords)，生成一个 16 位密码。

把这三样填进 App 的「投递设置」即可。设置只保存在本机 `~/.kindle_sender.json`。

## 功能

- 章节自动识别：`第一章 / 第三回 / 卷二 / Chapter 1 / PART I` 等
- 中文 / 英文自动判别（缩进、语言元数据相应调整）
- 生成标准 EPUB 3（Kindle 官方推荐格式，Send-to-Kindle 直接支持）
- 不想走邮件？「只导出 EPUB」后用 USB 拷进 Kindle 也行
- 纯标准库核心，零第三方依赖（打包窗口用 pywebview）

## 构建

```
python make_icon.py                       # 生成 app.ico（需要 Pillow）
python -m PyInstaller --onefile --windowed --name Kindle-Sender --icon app.ico --add-data "ui.html;." win_app.py
```

## 隐私

所有处理都在本机完成；你的文字与应用密码不经过任何第三方服务器，邮件直接从你的邮箱发往亚马逊。
