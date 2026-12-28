# 爱湫 (AiQiu) 纯 3D 模块化多装扮桌宠工程 (`aiqiu_desktop_pet`)

基于 **KuroCat (MIT)** 开放角色架构与 `eir_model_editor` **AIQ11 Pro 真实雕刻三维网格/光学面罩贴图** 定制的 **纯 3D、均衡萌系比例、多主题装扮、三场景垂钓、单 L2 能效核簇隔离且零音频开销** 的桌宠套件。

## 模块化项目架构

```text
aiqiu_desktop_pet/
├── aiqiu/                      # 核心模块化 Python 包 (全程零 .pyc 字节码污染，纯 3D 架构)
│   ├── assets/                 # 轻量化真实雕刻基准网格 (aiqiu_pro_rig.npz) 与光学面罩/星空虹膜底图
│   ├── theme.py                # 20 材质色板、20 骨骼拓扑、四款 3D 主题装扮与纯静音常量
│   ├── model3d/                # 3D 真实模型提取、可爱比例重塑与立体道具组装管线
│   │   ├── eir_extractor.py    # 从 eir_model_editor 提取 URDF/GLB 真实网格、内外壁隔离减面与 ~3.7 头身比例重塑
│   │   ├── atlas.py            # 512×512 光学面罩四表情合成器、20 格材质色板与纯 3D 胸像缩略图光栅器
│   │   ├── props.py            # 骨骼绑定 3D 编织渔夫草帽、红白浮漂、能量竹蜻蜓、推进背包、黄金小皇冠与红围巾
│   │   ├── primitives.py       # 向量化 NumPy 几何原语与空间属性哈希焊接 / 100% 零退化面剔除器
│   │   ├── glb_writer.py       # 紧凑 glTF 2.0 序列化 (uint16 索引 / uint8 骨骼与归一化权重)
│   │   └── rig.py              # 四款 3D 爱湫主题装扮组装器
│   └── runtime/                # 系统资源隔离、2D 残留净化、3D 出海垂钓与多样化互动编排
│       ├── activities.py       # 3D 出海帆船垂钓玩法/规则/鱼竿管家、渔获图鉴、四款 3D 换装与多样化互动剧本
│       ├── mcp_client.py       # 单调 RPC ID、优雅离线处理的纯无声本地 MCP 客户端
│       ├── packager.py         # 原子落盘、旧 2D 残留彻底清除与纯内存四款 3D Drop-in 热导入
│       ├── service.py          # 单 E-Core L2 缓存簇探测、JSC/Skia 瘦身与无竞态 systemd 重启
│       └── upgrader.py         # 双源回退、SHA-256 校验与替换前 ldd 预检的免 sudo 升级器
├── tests/
│   └── test_pipeline.py        # 2D 彻底清除校验、四款 3D 比例不变量、零退化面与运行时自动化测试
├── aiqiu_ctl.py                # 统一命令行控制台 (全局软链 `~/.local/bin/aiqiu`)
└── install_linux.sh            # 免 sudo 一键引导部署入口
```

## 一键部署与自检（Linux 免 `sudo`）

```bash
chmod +x install_linux.sh
./install_linux.sh
aiqiu test                      # 运行四款 3D 比例/拓扑与运行时不变量自动化测试
```

## 四款 3D 主题装扮、三场景垂钓与多样化互动命令

```bash
# 1. 四款纯 3D 主题装扮一键热切换（也可在桌宠右键菜单「角色」中点击切换）
aiqiu skin std                  # 🤖 爱湫 · 元气标准（真实 AIQ11 Pro 雕刻装甲 + 璀璨深紫星空甜笑眼）
aiqiu skin angler               # 🎣 爱湫 · 海钓达人（3D 编织宽檐渔夫草帽 + 金鱼徽章 + 腰侧红白浮漂）
aiqiu skin explorer             # 🚀 爱湫 · 星际探索（3D 荧光能量竹蜻蜓旋翼 + 背部双喷口推进小背包）
aiqiu skin champion             # 👑 爱湫 · 金冠大师（3D 宝石黄金小皇冠 + 暖红针织小围巾 + ^_^ 弯月笑眼）

# 2. 3D 出海垂钓与水族箱管家（自动换上 3D 海钓草帽装，右键桌宠 -> ✨互动 -> 🎣开始钓鱼 即可畅玩）
aiqiu fish start                # 换上 3D 海钓草帽装并就绪「⛵ 出海帆船 3D 垂钓」（双脚稳踏柚木甲板，零穿模）
aiqiu fish auto / manual        # 切换「🤖 自动陪伴抛收竿」与「🎮 手动控竿博弈」玩法
aiqiu fish casual / focus       # 切换「☕ 休闲无限抛竿」与「⌨️ 防摸鱼打字攒竿」规则
aiqiu fish gold / classic       # 切换「🥇 黄金鱼竿」与「🎣 经典鱼竿」装备
aiqiu fish dex                  # 查看累计渔获、备用竿数与水族箱珍稀鱼种图鉴

# 3. 多样化灵动互动剧本与日常控制
aiqiu dance                     # SuperMimic 机械臂节拍律动 + 招牌托腮定格连招
aiqiu patrol                    # 实验室激光雷达与多传感器状态巡检连招
aiqiu cheer "实验一次收敛！"    # 欢呼跳跃庆祝连招
aiqiu fortune                   # 抽取爱湫每日科研与海钓幸运签
aiqiu pomodoro 25               # 开启 25 分钟纯无声番茄专注伴学计时
aiqiu greet / pat / boop / curious / dizzy / angry / sleep / wake
aiqiu think "规划轨迹中"        # 持续右手托腮思考姿态 + 状态气泡
aiqiu work  "训练策略中"        # 双机械臂自动敲击 3D 键盘 + 状态气泡
aiqiu rebuild / upgrade / status
```

## 核心设计亮点

- **真实雕刻网格 + `~3.7` 头身萌系黄金比例**：直接提取 `eir_model_editor` 中 `AIQ11 Pro` 的真实雕刻头盔、波浪 M 浓眉、耳舱、立体 `EIR` 胸甲、深橄榄绿柔性腰套、三指灵巧手与钴蓝运动鞋，结合 `scale=1.12, offsetY=-0.02` 精确落地校准，既大眼灵动又彻底告别「头大身体小」与钓鱼船底穿模。
- **纯 3D 零 2D 冗余 + 纯静音单 L2 簇硬隔离**：彻底移除 2D 代码与历史 2D 皮肤缓存；全程硬编码无声（`0` 音频线程），自动绑定混合架构 CPU 单组 4 核能效核 L2 缓存簇（如 `i9-14900K` `CPU 28–31`）并关闭重型 JSC FTL JIT。
