# CiA 402 (サーボドライブ)

サーボドライブの、**電源の入れ方と動かし方の共通ルール**です。EtherCAT のドライブの多くが、このルールに従います。CoE の上に載るので、[SDO](../data/sdo.md) と [PDO](../data/pdo.md) で操作します。

## はじめての人へ

EtherCAT の `OP` と、ドライブの `Operation enabled` は**別のもの**です。

| | EtherCAT の状態 | ドライブの状態 |
|---|---|---|
| 意味 | 通信の準備ができた | モーターに電流を流せる |
| 見る場所 | AL Status `0x0130` | statusword `0x6041` |
| 変え方 | AL Control `0x0120` | controlword `0x6040` |

「OP になったのに動かない」は、2 つ目の状態がまだ上がっていないだけのことが、よくあります。

## イメージ

車の発進の手順です。鍵を挿し (Shutdown)、エンジンをかけ (Switch on)、ギアを入れる (Enable operation)。順番を飛ばすと動きません。事故が起きたら (Fault)、原因を除いて、**はじめからやり直し**です。

![ドライブの状態遷移](../images/cia402/state-machine.png)

## statusword で状態を読む

| 状態 | マスク | 値 | よく見る値 |
|---|---|---|---|
| Not ready to switch on | `0x4F` | `0x00` | |
| Switch on disabled | `0x4F` | `0x40` | `0x0240`、`0x0250` |
| Ready to switch on | `0x6F` | `0x21` | `0x0231` |
| Switched on | `0x6F` | `0x23` | `0x0233` |
| Operation enabled | `0x6F` | `0x27` | `0x0237`、`0x1237` |
| Quick stop active | `0x6F` | `0x07` | `0x0217` |
| Fault reaction active | `0x4F` | `0x0F` | |
| Fault | `0x4F` | `0x08` | `0x0218` |

**必ずマスクしてから比べます**。ROS 2 のドライバーの実装も、同じ値を使っています。

出典: [`ethercat_generic_plugins/ethercat_generic_cia402_drive/src/generic_ec_cia402_drive.cpp` L200–L220](https://github.com/ICube-Robotics/ethercat_driver_ros2/blob/fb0298960a0fcb0455df6266c09ec752bd042d57/ethercat_generic_plugins/ethercat_generic_cia402_drive/src/generic_ec_cia402_drive.cpp#L200-L220)

```cpp
DeviceState EcCiA402Drive::deviceState(uint16_t status_word)
{
  if ((status_word & 0b01001111) == 0b00000000) {
    return STATE_NOT_READY_TO_SWITCH_ON;
  } else if ((status_word & 0b01001111) == 0b01000000) {
    return STATE_SWITCH_ON_DISABLED;
  } else if ((status_word & 0b01101111) == 0b00100001) {
    return STATE_READY_TO_SWITCH_ON;
  } else if ((status_word & 0b01101111) == 0b00100011) {
    return STATE_SWITCH_ON;
  } else if ((status_word & 0b01101111) == 0b00100111) {
    return STATE_OPERATION_ENABLED;
  } else if ((status_word & 0b01101111) == 0b00000111) {
    return STATE_QUICK_STOP_ACTIVE;
  } else if ((status_word & 0b01001111) == 0b00001111) {
    return STATE_FAULT_REACTION_ACTIVE;
  } else if ((status_word & 0b01001111) == 0b00001000) {
    return STATE_FAULT;
  }
  return STATE_UNDEFINED;
}
```

### 残りのビット

| ビット | 名前 | デバッグでの意味 |
|---|---|---|
| 4 | Voltage enabled | 0 なら**主回路の電源**が来ていない |
| 5 | Quick stop | **0 のとき**クイックストップ中(逆向き) |
| 7 | Warning | まだ動くが、注意がある |
| 9 | Remote | 0 なら、controlword を受け付けない(パネル操作中など) |
| 10 | Target reached | モードによって意味が違う |
| 11 | Internal limit active | リミットスイッチ、トルク制限など |
| 12 | モードごと | CSP などでは、1 = 目標に従っている |
| 13 | モードごと | 位置のモードでは、1 = 偏差が大きすぎる |

## controlword で状態を進める

| 値 | 名前 | 使う場面 |
|---|---|---|
| `0x0006` | Shutdown | 1 段目 |
| `0x0007` | Switch on | 2 段目 |
| `0x000F` | Enable operation | 3 段目。動いている間も送り続ける |
| `0x0002` | Quick stop | 急いで止める |
| `0x0000` | Disable voltage | 電流を切る |
| `0x0080` | Fault reset | Fault から戻す |

手順は「**今の状態を読み、それに合う値を送り、変わるのを待つ**」の繰り返しです。

1. `0x40` なら `0x0006` を送る。
2. `0x21` になったら `0x0007` を送る。
3. `0x23` になったら `0x000F` を送る。
4. `0x27` になったら、目標値を動かし始める。

時間を決めて「100 ms ごとに次を送る」だけの作りは、装置の準備が遅れたときに失敗します。

### Fault reset は「変化」で働く

ビット 7 は、**0 から 1 に変わった瞬間**だけ効きます。`0x0080` を送り続けても、2 回目以降の Fault は消えません。一度 `0x0000` に戻してから、もう一度 `0x0080` を送ります。

原因が残っていると、消してもすぐに Fault に戻ります。

## 実際の動き

<!-- labs 8 -->

```text
== 実験 8: ドライブを動かす ==
  control 0x0000 -> status 0x0240 位置   1000  Switch on disabled
  control 0x000F -> status 0x0240 位置   1000  いきなり 0x0F: 進まない
  control 0x0006 -> status 0x0221 位置   1000  Ready to switch on
  control 0x0007 -> status 0x0223 位置   1000  Switched on
  control 0x000F -> status 0x0227 位置   1000  Operation enabled
  control 0x000F -> status 0x0227 位置   1100  目標を 100 ずつ動かす
  control 0x000F -> status 0x0227 位置   1200  目標を 100 ずつ動かす
  control 0x000F -> status 0x0227 位置   1300  目標を 100 ずつ動かす
  control 0x000F -> status 0x0208 位置   1300  目標を急に飛ばした: Fault
  0x603F (エラーコード): 0x8611
  control 0x0006 -> status 0x0208 位置   1300  0x06 に戻しても Fault のまま
  control 0x0080 -> status 0x0240 位置   1300  Fault reset (ビット 7 の立ち上がり)
```

- 2 行目: いきなり `0x000F` を送っても、進みません。
- 9 行目: 目標が現在位置から離れすぎて、Fault になりました。
- 11 行目: `0x0006` を送るだけでは、Fault から出られません。

## 次に読むもの

- [モードと単位](modes.md): CSP、CSV、CST の選び方と、単位の換算
- [ドライブが動かないとき](../debug/drive.md): 調べる順番

## 注意点

- Operation enabled にする**直前**に、目標位置を現在位置に合わせます。0 のままにすると、0 の位置へ飛び出します。
- 正常に止めるときは、減速してから `0x0007` → `0x0006` → `0x0000` と下げます。いきなり通信を切ると、ウォッチドッグの停止になります。
- ビット 4 が 0 のまま、または Switch on disabled から進まないときは、主電源と STO(安全トルク遮断)の配線を先に見ます。
