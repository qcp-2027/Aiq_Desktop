# 爱湫 (AiQiu) 桌宠精简工程 (`aiqiu_desktop_pet`)

基于 **KuroCat (MIT)** 开放角色架构为本机机器人 **爱湫 (AiQiu)** 定制的 **纯无声、低占用 3D 全骨骼 & 2D 多表情** 桌宠套件。

## 一键部署与升级（Linux 免 `sudo`）

```bash
chmod +x install_linux.sh
./install_linux.sh
```

## 文件说明

- `install_linux.sh`：拉取并校验官方 KuroCat Linux 包、配置 NVIDIA 透明窗口防崩溃包装层、绑定混合架构能效核 `systemd` 服务并部署桌宠。
- `build_aiqiu_glb.py`：内存构建 **3D 骨骼蒙皮模型**（20 骨骼 + `512×512` 紧凑图集，11,520 三角面自适应 LOD）。
- `build_aiqiu_2d.py`：内存构建 **2D 12 图层互动精灵**（`320×320` 超采样抗锯齿，含光标追随星空眼、眨眼、摸头笑眼、打盹、密码防窥护盾与双机械手）。
- `aiqiu_ctl.py`（全局命令 `aiqiu`）：纯内存打包热重载与无声交互控制台。

## 交互控制命令

```bash
aiqiu upgrade            # 一键同步上游最新 KuroCat 开源发行版并热重载爱湫
aiqiu start / stop       # 启动 / 停止桌宠服务
aiqiu 3d / 2d            # 一键切换 3D 全骨骼机甲 / 2D 多表情模式
aiqiu greet [台词]       # 挥手打招呼气泡 + 开心跳跃
aiqiu dance              # SuperMimic 机械臂律动 + 托腮定格连招
aiqiu pat / boop         # 摸头红晕 / 戳眉骨 Q 弹反馈
aiqiu curious / dizzy    # 歪头好奇 / 陀螺仪眩晕
aiqiu think "规划轨迹中" # 持续右手托腮思考姿态 + 状态气泡
aiqiu work  "训练策略中" # 双机械臂自动敲击 3D 键盘 + 状态气泡
aiqiu done  "任务完成"   # 完成庆祝动作
aiqiu rebuild            # 修改模型/贴图代码后一键热重载上屏
```

## 上游新特性适配与资源隔离

- **适配 KuroCat v5.2.8+ 新特性**：支持 `characterType: "mascot"` 角色分类、校准颅心 `head` 骨骼枢轴以适配 Skills API v4（3D 极光冰钓、四猫飞车、棋牌联机等技能坞）的 3D 头像正交聚焦（`getHeadFocusBox`）与 3D 蒙皮机械臂实时截取（`getArmCaptureSpec`），同时保持零常驻 `AnimationMixer` 以兼容上游渐进式低帧率待机（`18 FPS → 0 FPS` 深度休眠与工作集内存自动裁剪）。

- **纯静音零音频开销**：启动前预置全局无声与 30 FPS 帧率上限、全屏自动退让，彻底不初始化任何音频解码线程。
- **大小核与 Cgroup 隔离**：自动识别 Intel 混合架构能效核（如 `i9-14900K` 的 `CPU 16–31`）绑定 `CPUAffinity`，配合 `Nice=10`、`CPUWeight=20`、`CPUQuota=35%`、`IOSchedulingClass=idle` 与 `MemoryHigh=420M`，确保高性能 P 核 100% 留给仿真、训练与实时控制任务。
