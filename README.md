# 爱湫 (AiQiu) 模块化低占桌宠工程 (`aiqiu_desktop_pet`)

基于 **KuroCat (MIT)** 开放角色架构为本机机器人 **爱湫 (AiQiu)** 定制的 **纯无声、单 L2 能效核簇隔离、3D 全骨骼 & 2D 多表情** 模块化桌宠套件。

## 模块化项目架构

```text
aiqiu_desktop_pet/
├── aiqiu/                      # 核心模块化 Python 包 (全程零 .pyc 字节码污染)
│   ├── theme.py                # 统一配色色板、20 骨骼布局 (颅心 head 枢轴) 与无声低占常量
│   ├── model3d/                # 3D 全骨骼 GLB 向量化生成与紧凑压缩管线
│   │   ├── atlas.py            # 512×512 程序化贴图图集 + PNG8 FASTOCTREE 无抖动量化
│   │   ├── primitives.py       # 全向量化 NumPy 几何原语 + 空间属性哈希焊接 + 100% 零退化面剔除
│   │   ├── glb_writer.py       # 紧凑 glTF 2.0 序列化 (uint16 索引 / uint8 骨骼与归一化权重)
│   │   └── rig.py              # 爱湫 20 骨骼机甲组装器
│   ├── sprite2d/               # 2D 12 图层互动精灵构建管线
│   │   └── layers.py           # 640→320 严格 2x 整数超采样 + 向量化面罩渐变 + 透明通道无损净化
│   └── runtime/                # 系统资源调度、原子落盘与免 sudo 生命周期管理
│       ├── mcp_client.py       # 单调 RPC ID、优雅离线异常处理的无声 MCP 客户端
│       ├── packager.py         # fsync+os.replace 原子配置落盘与纯内存 Drop-in 热导入打包
│       ├── service.py          # 单 E-Core L2 缓存簇探测、JSC/Skia 裁剪与无竞态 systemd 重启
│       └── upgrader.py         # 双镜像源回退、SHA-256 校验与替换前 ldd 预检的内核升级器
├── tests/
│   └── test_pipeline.py        # 3D 拓扑/法线/零退化面、2D Alpha 净化与运行时不变量自动化测试
├── aiqiu_ctl.py                # 统一命令行控制台 (全局软链 `~/.local/bin/aiqiu`)
└── install_linux.sh            # 免 sudo 一键引导部署入口
```

## 一键部署与自检（Linux 免 `sudo`）

```bash
chmod +x install_linux.sh
./install_linux.sh
aiqiu test               # 运行 3D/2D/运行时完整性自动化测试套件
```

## 交互控制命令

```bash
aiqiu upgrade            # 双源校验升级官方最新 KuroCat Linux 发行版并热重载爱湫
aiqiu rebuild            # 纯内存重新构建 3D/2D 资产、刷新系统隔离配置并热重载上屏
aiqiu start / stop       # 无竞态启动 / 安全停止桌宠服务 (kurocat.service)
aiqiu 3d / 2d            # 一键热切换「爱湫 · 3D机甲」与「爱湫 · 2D灵动」
aiqiu greet [台词]       # 挥手打招呼气泡 + 开心跳跃
aiqiu dance              # SuperMimic 机械臂律动 + 托腮定格连招
aiqiu pat / boop         # 摸头红晕 / 戳眉骨 Q 弹反馈
aiqiu curious / dizzy    # 歪头好奇 / 陀螺仪眩晕
aiqiu think "规划轨迹中" # 持续右手托腮思考姿态 + 状态气泡
aiqiu work  "训练策略中" # 双机械臂自动敲击 3D 键盘 + 状态气泡
aiqiu done  "任务完成"   # 完成庆祝动作
aiqiu status             # 查看运行健康度、当前模式与绑定的 E-Core L2 缓存簇
```

## 核心性能与系统资源隔离设计

1. **单 4 核能效核 L2 缓存簇硬隔离（如 `i9-14900K` `CPU 28–31`）**：通过 `sysfs` 自动识别编号最末端的一组共享 4 MB L2 缓存的能效核簇绑定 `CPUAffinity`，不仅 100% 释放全部 P 核（`0–15`）与其余 75% E 核（`16–27`）共 28 个逻辑核心给实时控制/仿真任务，还使 `sched_getaffinity()` 返回 4 核，将 `KuroCat` 主进程线程池缩减 **27.9%（43 → 31）**、总线程降至 **90**，并使进程间 Cairo SHM 共享帧缓冲完全命中同一块 L2 Cache。
2. **JavaScriptCore 与 WebKitGTK 内存瘦身**：关闭重型第 4 层 B3 FTL JIT 编译器（`JSC_useFTLJIT=false`），保留轻量 Baseline/DFG JIT，限制 `DFGCompilerThreads=1`、`GCMarkers=1`、`MALLOC_ARENA_MAX=2` 与 `MemoryHigh=320M` / `CPUQuota=30%`，实测整组服务总 PSS 内存降低 **21.6%（334.5 MB → 262.1 MB）**、私有脏页 `Private_Dirty` 降低 **26.5%（253.1 MB → 185.9 MB）**。
3. **3D/2D 资产与显存压缩**：3D 模型采用空间属性顶点焊接、100% 零面积退化面剔除（剔除 774 个极点退化三角形）、`uint16` 索引与 `uint8` 骨骼权重编码及 PNG8 无抖动量化图集，GLB 体积缩减 **46.7%（573.3 KB → 305.3 KB）**、VBO/EBO 显存占用降低 **~45%**；2D 采用 `640→320` 严格 `2x` 整数超采样与向量化渐变，构建峰值像素内存降低 **61%**。
4. **纯静音零音频开销 & 渐进式深度休眠**：全程硬编码无声配置，零 PipeWire/GStreamer 音频线程；保持零常驻 `AnimationMixer`，完整激活 KuroCat v5.2.8+ `18 FPS → 0 FPS` 深度休眠与工作集内存自动裁剪。
