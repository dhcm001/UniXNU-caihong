# 性能基线分析（2027-01-01，caihong / OPD2404 / iPadOS 18.6.2 22G100）

本文件是首轮性能基线抓取的结果与优化线索，供协作开发者直接上手。原始 syslog 体积大且含运行时数据，未随包分发；数值汇总见 `docs/report_0038_author.json`，可按文末方法在本地重新采集复现。

- 测试镜像：`images/boot-ufswake-vroot-v2.img`（公开版）
- 测试状态：Data 窗口已重置后的稳定态；界面语言 zh_CN；Wi‑Fi 已连；设备通过 USB 接主机用 `pymobiledevice3` 抓 `syslog live`
- 采集窗口：
  - 空载：开机后约 2.5 min 抓 60 s（463,458 条主日志 / 102 MB）
  - 交互：4 min（解锁 → 设置滚动 → Safari → 回主屏打开应用 → 锁屏再解锁；808,519 条 / 194 MB）
- 设备时间注意：抓取中途 NTP 把 RTC 从 2027-03-27 校到 2027-01-01；日志里 `dasd` 历史窗口报错、Biome `BMFrameWriteStatusError`（时间戳倒序）属测量噪声。

---

## 1. 指标与数据来源（作者自带诊断）

日志里有大量内核/用户态性能计数器（`cai-*`、`nm-opd-*` 等标记），可用仓库 `board/device/scripts/report-opd2404-22G100.py <syslog>` 汇总，或按下表手工解析：

| 标记 | 含义 / 定义 |
| --- | --- |
| `cai-ui: jobs late near slow floor boost hint` | 仅统计**触摸交互期间**（点按/惯性 650 ms 内）的 compositor GPU job 耗时（`CaihongGpuProbe.cpp`）：`late` = 耗时 > 1 帧（120 Hz 下 8.33 ms），`slow` = > 8.0 ms（>153600 ticks @19.2 MHz），`near` = ≥5.2 ms |
| `cai-exec: ticks over2 over4 cap hz` | GPU job 总 ticks、>2 帧（>16.7 ms）次数、>4 帧次数、是否被 cap、面板激活 Hz |
| `cai-wall: tracked late outside` | wall-clock 帧配对与延迟计数 |
| `nm-opd-shape: w= count queue submit finish late slow turns invalid` | `NativeAdrenoMetalV2.mm` 的全屏命令缓冲统计（`OpdFrameState.h`）：`late` = 从 accept 到 finish > 1/120 s，`slow` = > 1/60 s；`queue`/`submit`/`finish` 为累计 µs（queue=等待进内核，submit=内核提交到 GPU 开始，finish=GPU 开始到完成回调） |
| `nm-slow-cb: proc ms draws disp rp WxH mrt ...` | 单次提交回调 > 10 ms 的采样（`backboardd` / `MercuryPosterExtension`） |
| `cai-dvfs: stock row req_mhz observed_mhz temp_dc ...` | GPU DVFS 状态；本机 GPU 表最高档 834 MHz（`board/device/package/board473/PadA750DcvsSource.h`） |
| `cai-ddr37: peak_mean_pct` | DDR 带宽利用率（多通道 peak/mean 百分比） |
| `cai-bw: measured applied samples hold fail` | GPU 总线带宽测量/应用值（MB/s 量级） |
| `caihong-perf: irq sub ... cpu=x/y/z/wMHz` | GPU 中断数、提交数、CPU 四簇频率 |
| `caihong-method: <id> calls errors last` | Adreno user client 方法统计：3=BoMap，6=WaitFence（`NativeAdrenoABI.h`） |
| `HangTracer: Hang detected: <sec>s` | 系统检测的主线程卡顿 |
| `cai-scan / cai-flow / cai-queue / cai-tiles / cai-blur27 ...` | 合成器扫描/队列/Tile/模糊路径等细项 |

---

## 2. 关键结果

### 2.1 卡顿（HangTracer）

- 空载 60 s（开机后索引期）：SpringBoard 0.52 s / 0.32 s，Spotlight 0.48 s / 0.38 s（后两条重复上报）。
- 交互 4 min 内 7 次：
  - SpringBoard：0.43 s、0.40 s（设置启动阶段）、0.27 s ×2、0.86 s（`overlaps with non-responsive assertion`）
  - MobileSafari：0.73 s、0.40 s（启动/切前台）

### 2.2 120 Hz 合成掉帧

- `cai-ui`（累计，开机起）：jobs=8564，**late=1190（13.9%）**，**slow=1282（15.0%）**，near=2960，floor=12512，boost=321，hint=6369。交互抓取窗口内增量：+4813 jobs / +661 late（13.7%）/ +706 slow（14.7%）；最重的一个 15 s 窗口 784 jobs 中 336 late / 352 slow（≈45%）；纯待机窗口全 0。
- `cai-wall`：tracked=16437，late=2072（12.6%）。
- `cai-exec`：over2=14，over4=0，hz=120。
- `nm-opd-shape`（w=3000）：首尾累计 count 4224→13696（+9472），late 668→2058（+1390，**14.7%**），slow 74→324（+250，**2.6%**）；每 128 帧一批，交互时单批 late 最高 115/128、slow 最高 52/128；待机窗口 late/slow=0。
- `nm-slow-cb`：30 次，中位 12.7 ms、p90 30.7 ms、最大 32.1 ms；来源 backboardd ×23（3000×2120 ×21）、MercuryPosterExtension ×7（2120×3000 ×7）。
- `cai-ddr37`：交互窗口 `peak_mean_pct` 多次 93–100 / 56–82 / 41–62 / 68–93；待机约 1–3 / 10–13 / 4–5 / 18–21。
- `cai-dvfs`：req 231–834 MHz、observed 487–834 MHz，fail=0；交互时 `req_mhz=834 observed_mhz=834` 已满频，掉帧依旧。
- `cai-bw`：measured/applied 最高 27,650–28,550（GB/s 量级见上文口径），fail=0。
- `caihong-perf`：`irq≈sub`（末值 18784 vs 18788），几乎每次提交一次中断；CPU 频率待机 364/499/480/844 MHz → 交互 2265/2956/3052/3148 MHz（升频正常，不是 CPU 降频）。

### 2.3 GPU/同步异常计数

- `caihong-method`（末次快照）：
  - method 3 **BoMap**：calls=7253，errors=2048（28.2%）——源码注释说明多数是「已映射」失败；
  - method 6 **WaitFence**：calls=19103，errors=337（1.8%），最后一次错误码 **`0xe00002d6`（kIOReturnTimeout）**——重点排查；
  - Submit 方法未出现在错误列表（无错误）。
- `runningboardd: setGPURole:pid: failed due to nil IOGPU device ref` ×113。
- WebKit 沙盒拒绝 `mach-lookup com.apple.diagnosticd`：1,747 + 1,313 条（诊断噪声，不是主因）。

### 2.4 系统侧噪音/开销（交互 4 min 日志量）

| 进程 | 行数 | 说明 |
| --- | ---: | --- |
| BackgroundShortcutRunner | 179,270 | DEBUG 171,587 / ERROR 3,327；00:35 一分钟 84k，快捷指令实体/本地化索引风暴，最后一条在 00:35:39（其停止后 00:37 仍有 45% slow 掉帧） |
| SpringBoard | 80,731 | Accelerometer 5,390、edge transition 5,060、scene update 等；ERROR 1,278 |
| dasd | 55,818 | ERROR 12,923（`Insufficient history window` 5,820、`deviceActivityLikelihood nil` 5,820 等，多因 RTC 校时跳变） |
| runningboardd | 42,632 | |
| backboardd | 40,577 | |
| locationd | 38,388 | Wi‑Fi 扫描请求频繁 |
| wifid | 38,306 | 高频 XPC `GET CURR KNOWN NETWORK`（bluetoothd/sharingd/rapportd 各约 350 次/4 min）；Cyclops/QBSS IE 解析错 527+29 |
| MobileSafari | 21,280 | |
| networkserviceproxy | 18,984 | 未登录 CloudFeatures 报错 600 |
| duetexpertd | 18,639 | |
| bluetoothd | 15,401 | |
| WidgetRenderer_Default | 12,044 | |
| PerfPowerServices | 11,697 | |
| lsd | 11,622 | 空载基线里 lsd 达 106,315 行/60 s |

日志体积：空载 102 MB/60 s、交互 194 MB/4 min（≈0.8 MB/s，全量 DEBUG 级）。内核自身还每 15 s 打一批 `cai-*` 诊断，`nm-opd-shape` 每 128 帧打一次 os_log。

---

## 3. 结论：更像「运行效率」问题，不是 GPU 算力不够

- GPU 已顶满 834 MHz 仍掉帧，不能靠提频解决；
- 平均全屏命令缓冲 ≈ queue 17 µs + submit 1.09 ms + finish 3.83 ms ≈ **4.9 ms**（120 Hz 预算 8.33 ms，平均已占 59%），余量仅 3 ms 多；问题集中在尾延迟（14.7% late）；
- 按 3000×2120 RGBA 读+写 ≈51 MB/全屏等效 pass、27 GB/s 带宽 ≈1.9 ms/pass：平均 3.8 ms ≈ 2 个全屏等效 pass，慢帧可达 4–8 pass；
- 交互期 DDR 峰值 93–100% 说明全屏多 pass/拷贝把带宽吃满；
- 内核是 DEVELOPMENT 配置（`kernel.development`）且 DEBUG 日志全开，后台索引/守护进程噪音大；
- CPU 频率正常，不是 CPU 瓶颈。

---

## 4. 优化候选（建议按此做 A/B，同一操作序列 60–90 s 一抓）

1. **合成器/GPU 路径效率**
   - damage 裁剪几乎无效：`nm-opd-tiles passes=6071 trimmed=73 empty=49`；
   - 模糊回退多：`nm-opd-blur27 fallback=3273`；
   - 全屏 pass/拷贝过多（每帧 2+ 个全屏等效带宽 pass），可评估 overlay/direct scanout、UBWC/压缩、减少中间 RT；
   - 重点 offender：`nm-slow-cb` 全屏回调（backboardd 3000×2120、MercuryPoster 2120×3000 达 30 ms）。
2. **提交与同步路径**
   - `nm-opd-shape submit` 平均 1.09 ms/帧（帧预算 13%）——检查 `NativeAdrenoUserClient::submitInner/submitManifest` 的锁、校验、VM 表操作与每次提交的统计开销；
   - `irq≈sub`，评估中断合并/批量提交；
   - WaitFence 超时 337 次（`0xe00002d6`）：排查 `waitFence` 超时阈值/等待方式、fence 完成路径、GPU hang 恢复；
   - BoMap 失败 28.2% 是否可避免（重复映射重试路径的开销）；
   - `setGPURole ... nil IOGPU device ref` ×113：补 GPU 角色/功耗管理。
3. **内核与日志效率**
   - 试 RELEASE 内核配置（vs 当前 DEVELOPMENT）；
   - 关闭/降级诊断日志（`cai-*` IOLog、`nm-opd-*` os_log、`caihong-method` 等）做对照；
   - 抑制后台 DEBUG 日志与高频唤醒：BackgroundShortcutRunner 首次索引行为、SpringBoard 加速度计/边缘日志、wifid 被其它守护进程高频查询、dasd 在时间跳变后的重复查询。
4. **存储 I/O**
   - 当前 boot args `data-fua=1`（write-through，每次写同步等 FUA）；PersistOverlay.h 已实现 write-back（`data-fua=0` + 5 s 空闲 flush），可改 boot args 重打做 I/O 密集场景（首次索引、应用安装）对照。
5. **需要调用栈时**
   - 设备端触发 sysdiagnose（音量+、音量-、电源长按）后 `pymobiledevice3 crash sysdiagnose` 拉取（含 spindump/hang 栈）。

---

## 5. 如何复现采集

```bash
# 1) 启动系统并连接 USB（pymobiledevice3 usbmux list 能看到 iPad16,5 / 18.6.2 / 22G100）
# 2) 采集 60 s 空闲或操作期间的 syslog
python -m pymobiledevice3 syslog live -o perf.log
# 3) 用仓库脚本汇总（数值结果，不打印原始隐私内容）
python board/device/scripts/report-opd2404-22G100.py perf.log > report.json
# 4) 关注字段：cai-ui、cai-wall、nm-opd-shape、nm-slow-cb、cai-ddr37、cai-dvfs、caihong-method、cai-wall、cai-exec、HangTracer
```
日志时间戳对齐：RTC 被 NTP 校正前为 2027-03-27，校正后为当前时间，跨段统计注意分段或只看同一时段增量。
