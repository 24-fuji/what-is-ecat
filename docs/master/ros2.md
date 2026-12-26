# ROS 2 で使う

ROS 2 では、`ros2_control` のハードウェア部品として EtherCAT を使うのが一般的です。ここでは、IgH の上で動く [ethercat_driver_ros2](https://github.com/ICube-Robotics/ethercat_driver_ros2)(コミット `fb02989`)を扱います。

> この章は、**ソースと公式の文書を読んで**書きました。ビルドと実行はしていません。

## 全体の構成

```text
コントローラー (joint_trajectory_controller など)
      │  command / state interface
controller_manager  ── read() → update() → write() を一定の周期で呼ぶ
      │
ethercat_driver/EthercatDriver
      │  スレーブごとのプラグインと、YAML の設定
IgH EtherCAT Master(カーネル)── NIC ── ドライブ
```

不具合を調べるときは、**下から**確かめます。IgH だけで動かないものは、ROS 2 からも動きません。

1. ROS 2 を止めて、`ethercat slaves` で全台が `PREOP` か
2. ROS 2 を起動し、`ethercat slaves` で `OP` になるか
3. `ros2 control list_hardware_interfaces` で、名前がそろっているか
4. コントローラーが `active` か

## 設定ファイル

URDF に、周期とスレーブを書きます。

```xml
<ros2_control name="arm" type="system">
  <hardware>
    <plugin>ethercat_driver/EthercatDriver</plugin>
    <param name="master_id">0</param>
    <param name="control_frequency">500</param>
  </hardware>
  <joint name="joint_1">
    <state_interface name="position"/>
    <command_interface name="position"/>
    <command_interface name="reset_fault"/>
    <ec_module name="drive_1">
      <plugin>ethercat_generic_plugins/EcCiA402Drive</plugin>
      <param name="alias">0</param>
      <param name="position">0</param>
      <param name="mode_of_operation">8</param>
      <param name="slave_config">/path/to/drive.yaml</param>
    </ec_module>
  </joint>
</ros2_control>
```

スレーブごとの YAML には、識別番号、DC、SDO、PDO を書きます。説明のコメントを付けた例が [`examples/ros2/cia402_drive.yaml`](../../examples/ros2/cia402_drive.yaml) にあります。

## つまずく点

### 起動したまま、先に進まない

起動の処理は、**全部のスレーブの準備ができるまで、無限に待ちます**。時間切れはありません。

出典: [`ethercat_driver/src/ethercat_bus_manager.cpp` L338–L353](https://github.com/ICube-Robotics/ethercat_driver_ros2/blob/fb0298960a0fcb0455df6266c09ec752bd042d57/ethercat_driver/src/ethercat_bus_manager.cpp#L338-L353)

```cpp
bool running = true;
while (running) {
  // wait until next shot
  clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL);
  // update EtherCAT bus

  master_->update();

  // check if operational
  bool isAllInit = true;
  for (auto & module : ec_modules_) {
    isAllInit = isAllInit && module->initialized();
  }
  if (isAllInit) {
    running = false;
  }
```

ログが `Starting ...please wait...` や `Activated EcMaster!` で止まり、`System Successfully started!` が出ないなら、OP になれないスレーブが 1 台以上います。別の端末で調べます。

```bash
ethercat slaves
ethercat config
sudo dmesg | grep EtherCAT | tail -50
```

ROS 2 のログには、AL Status Code は出ません。**理由は `dmesg` のほうにあります**。

### 周期が合っていない

| 場所 | 項目 |
|---|---|
| コントローラーの YAML | `controller_manager` の `update_rate` |
| URDF | `control_frequency`(書かないと 100) |
| スレーブの YAML | `sdo` の `0x60C2`(補間の周期) |

**3 つを必ずそろえます**。`control_frequency` は、DC の SYNC0 の周期に使われます。`update_rate` が 500 Hz で `control_frequency` を書き忘れると、2 ms ごとに送るのに、SYNC0 は 10 ms の設定になります。

### 動いているのに、時々同期エラーになる

この版のドライバーは、DC に渡す時刻として、毎回 `clock_gettime(CLOCK_REALTIME)` を読んでいます。

出典: [`ethercat_interface/src/ec_master.cpp` L314–L319](https://github.com/ICube-Robotics/ethercat_driver_ros2/blob/fb0298960a0fcb0455df6266c09ec752bd042d57/ethercat_interface/src/ec_master.cpp#L314-L319)

```cpp
struct timespec t;

clock_gettime(CLOCK_REALTIME, &t);
ecrt_master_application_time(master_, EC_NEWTIMEVAL2NANO(t));
ecrt_master_sync_reference_clock(master_);
ecrt_master_sync_slave_clocks(master_);
```

ソースから考えられる弱点は 3 つです(推測で、実測はしていません)。

- 起床の揺れが、そのまま基準の時刻に入る
- NTP などが PC の時刻を直すと、急に飛ぶ
- 起動の前に 1 回だけ渡す時刻は `CLOCK_MONOTONIC` で、周期の中と種類が違う。SYNC0 の位相は[最初に渡した時刻](../debug/timing.md#起動するたびに違う)から決まるので、**起動のたびに、送信と SYNC0 の間隔が変わる**ことがある

出典: [`ethercat_interface/src/ec_master.cpp` L112–L123](https://github.com/ICube-Robotics/ethercat_driver_ros2/blob/fb0298960a0fcb0455df6266c09ec752bd042d57/ethercat_interface/src/ec_master.cpp#L112-L123)

```cpp
if (slave->assign_activate_dc_sync()) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  ecrt_master_application_time(master_, EC_NEWTIMEVAL2NANO(t));
  ecrt_slave_config_dc(
    slave_info.config,
    slave->assign_activate_dc_sync(),
    interval_,
    interval_ - (t.tv_nsec % (interval_)),
    0,
    0);
}
```

3 つ目に当たるなら、「起動し直すと、直ったり再発したりする」という症状になります。

切り分けるときは、時刻合わせを一時的に止めて比べます。詳しくは[マスターとの同期](../dc/tuning.md#渡す時刻の決まり-igh)にあります。

### リアルタイムの優先度

優先度を上げる関数 `setThreadRealTime()` は用意されていますが、`ethercat_driver` の中から呼んでいる場所は見つかりませんでした。優先度は、`controller_manager` の側で決まります。`ps -eLo tid,cls,rtprio,comm` で、本当に `FF` になっているか確かめます。

### 値がおかしい

| 症状 | 見るもの |
|---|---|
| 約 57 倍や、減速比の分だけ違う | YAML の `factor`。`position` の単位は rad |
| 向きが逆 | `factor` の符号。状態と指令の**両方** |
| いつも 0 | チャンネルの `state_interface` の名前が、URDF と同じか |
| 途中の項目からずれる | YAML のチャンネルの抜け。**使わない項目も全部書く** |

`factor` は、`値 → factor × 値 + offset` と掛けられます。状態(カウント → rad)と指令(rad → カウント)では、逆数になります。

### 目標を送っていないのに、動かない・動く

指令が `NaN` の間は、最後に読んだ位置を目標として送る設計です。モードを切り替えるときは、前のコントローラーを止め、指令が `NaN` に戻ることを確かめます。

## 便利な機能

- 実行中に SDO を読む: `ros2 run ethercat_manager ethercat_sdo_srv_server` を起動し、`ethercat_manager/get_sdo` サービスを呼ぶ。`ethercat upload` でも同じことができます。
- Fault を消す: `reset_fault` に 0 → 1 を送る。`auto_fault_reset: true` は、Fault を自動で消し続けます。**原因を隠すので、調べている間は使わない**でください。

## 注意点

- `Domain: WC …` と `Domain: State INCOMPLETE.` のログは、変化したときだけ出ます。起動中に何度か出るのは正常です。運転中に出たら、その時刻を記録します。
- WKC が揃わない周期でも、ドライバーは読んだ値をそのまま渡します。急に値が飛んで見えたら、同じ時刻の `Domain` のログを探します。
