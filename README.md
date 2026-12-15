# 爱湫 (AiQiu) 桌宠二次开发工程 (`aiqiu_desktop_pet`)

基于 **KuroCat (MIT 开源协议)** 开放角色插件架构（`kurocat_skin_package` + Local MCP）为本机机器人 **爱湫 (AiQiu)** 定制的 3D 全骨骼机甲 & 2D 多表情灵动桌宠工程。

## 快速安装与升级（Linux 免 `sudo` 一键部署）

```bash
chmod +x install_linux.sh
./install_linux.sh
```

> `install_linux.sh` 会自动拉取最新官方 KuroCat Linux 发行包并校验 SHA-256、免 `sudo` 部署至 `~/.local/`、注入 NVIDIA + WebKitGTK 2.50+ 透明窗口防崩溃保护（`WEBKIT_DISABLE_DMABUF_RENDERER=1`），并在本地按需生成 `dist/aiqiu.glb` 与 2D 图层包热加载上屏（构建产物已由 `.gitignore` 忽略，不入库）。

## 目录结构

- `install_linux.sh`：Linux 免 `sudo` 一键安装/升级 KuroCat 客户端、配置 NVIDIA 透明渲染兼容包装脚本并部署爱湫桌宠。
- `build_aiqiu_glb.py`：生成 **3D 全骨骼蒙皮模型 `dist/aiqiu.glb`**（20 骨骼 Humanoid Rig + 1024×1024 程序化贴图图集，含珍珠白头盔、抹茶绿双耳舱、标志性波浪浓眉、星空紫高光大眼、珊瑚粉腮红、钴蓝肩环、背部小提手、带白色刻度线的肘/膝关节盘及双机械手）。
- `build_aiqiu_2d.py`：生成 **2D 12 图层抗锯齿互动资源包 `dist/layers_2d/`**（含光标追随星空眼、自然眨眼、摸头红晕弯月笑眼 `^_^`、打盹休眠 `Zzz`、输入密码全息防窥护目镜 `🔒` 及双机械手）。
- `aiqiu_ctl.py`（软链至 `~/.local/bin/aiqiu`）：一键打包热重载工具 & 实时交互动作控制台。

## 常用交互命令（终端直接运行 `aiqiu`）

```bash
aiqiu greet              # 挥手打招呼气泡 + 开心跳跃
aiqiu dance              # SuperMimic 机械臂节拍律动 + 托腮定格连招表演
aiqiu pat                # 摸头充电互动（2D 弯月笑眼红晕 / 3D 欢快反馈）
aiqiu boop               # 戳眉骨传感器 Q 弹仰头反馈
aiqiu curious            # 歪头好奇盯屏幕
aiqiu dizzy              # IMU 陀螺仪眩晕摇晃
aiqiu think "规划轨迹中" # 持续保持右手托腮思考姿态 + 顶部状态气泡
aiqiu work  "训练策略中" # 双机械臂自动敲击 3D 机械键盘 + 状态气泡
aiqiu done  "导出完成！" # 任务完成欢呼庆祝 + 提示音
aiqiu 3d                 # 切换至「爱湫 · 3D机甲」全骨骼 IK 模式
aiqiu 2d                 # 切换至「爱湫 · 2D灵动」多表情图层模式
aiqiu eco [on|2d|off]    # 节能低占模式（30 FPS + 全屏退让 + 静音省掉音频线程池；eco 2d 切零 WebGL 模式）
aiqiu start / stop       # 通过 E 核隔离的 systemd 用户服务启动 / 停止桌宠
aiqiu rebuild            # 修改模型/贴图代码后一键重编译并热重载上屏
```

## 性能与系统资源调度优化特性

- **几何与显存瘦身**：3D 模型采用按屏幕像素占比的自适应 LOD 细分与隐藏端盖剔除（11,520 三角面 / 512×512 紧凑图集，较初版降低 ~65% 骨骼蒙皮顶点与 75% 贴图显存）；2D 模式采用 3.2× 超采样至 `320×320` 图层（降低 61% 位图解码内存），导入后自动清理 `.imported` 重复包。
- **线程池与内存碎片收敛**：默认限制 `WEBKIT_SKIA_CPU_PAINTING_THREADS=2`、`JSC_numberOfGCMarkers=2`、`MALLOC_ARENA_MAX=2`，避免在 32 核工作站上按核心数盲目扩池，开启 `fpsCap=30` 与 `yieldOnFullscreen=true`。
- **大小核隔离与 Cgroup 退让**：自动识别 Intel 混合架构（如 `i9-14900K`）并将桌宠进程树绑定至能效小核（`CPUAffinity=16-31`），配合 `Nice=10`、`CPUWeight=20`、`CPUQuota=35%`、`IOSchedulingClass=idle` 与 `MemoryHigh=420M`，确保 8 颗高性能 P 核 100% 留给机器人仿真、训练与 EtherCAT/ROS 2 实时任务。

## 桌面鼠标直接交互

- **真实打字 & 移动点击鼠标**：3D 双骨骼 IK 机械臂实时精准敲击对应 3D 机械键盘按键（抹茶绿 + 钴蓝专属背光），移动/点击鼠标时机械手自动滑向 3D 鼠标同步按压；星空大眼与头部实时跟随双屏光标。
- **点击 / 抚摸桌宠**：在桌宠头部上下滑动可“摸头充电”，点击额头/身体触发 Q 弹跳跃与表情反馈（全局快捷键 `Alt+Shift+1..6` 亦可随时切换表情）。
- **拎起拖拽 & 边缘探头**：鼠标按住桌宠拖拽时具有空中摆腿物理惯性，拖到屏幕左右边缘会自动半身探头偷看。

## 进阶：完整源码级二开（编译自定义 Tauri 客户端）

KuroCat 本体为 MIT 开源项目（`https://github.com/qianyiai/KuroCat`）。若后续需要修改底层 Rust/Three.js 渲染引擎：
```bash
sudo apt install libwebkit2gtk-4.1-dev libgtk-3-dev libayatana-appindicator3-dev
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
git clone https://github.com/qianyiai/KuroCat.git
cd KuroCat && npm install && npm run tauri build
```
