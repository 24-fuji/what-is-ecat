# 公式文書と実装の違い

文書や、見た目の印象と、実際のソースの動きが違う点の記録です。**ソースを優先**して書いています。

## IgH EtherCAT Master (1.6.14)

| 思いやすいこと | 実際 | 確かめ方 |
|---|---|---|
| `ecrt_slave_config_dc()` の SYNC1 のずらす時間が使える | 引数はあるが、**無視される** | ソース([`ecrt.h`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/include/ecrt.h#L1663)) |
| `ecrt_master_application_time()` は、毎回の値だけが大事 | **最初に渡した値**が、SYNC0 の位相の起点になる | ソース([説明](../debug/timing.md#起動するたびに違う)) |
| 時計が合わなければ、起動に失敗する | 警告を出して、**先に進む** | 下の引用 |
| `TIMED OUT` の時刻に、損失が起きた | 約 1 秒ごとの集計。実際はそれより前 | ソース |

出典: [`master/fsm_slave_config.c` L1479–L1483](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_slave_config.c#L1479-1483)

```c
if (diff_ms >= EC_DC_SYNC_WAIT_MS) {
    EC_SLAVE_WARN(slave, "Slave did not sync after %lu ms.\n",
            diff_ms);
} else {
    EC_SLAVE_DBG(slave, 1, "Sync after %4lu ms: %10u ns\n",
```

## SOEM (2.0.1)

| 思いやすいこと | 実際 | 確かめ方 |
|---|---|---|
| 起動しても、エラーカウンターは残る | `ecx_config_init()` が**消す** | ソース([引用](registers.md#エラーカウンター)) |
| ほとんどの環境でビルドできる | CMake **3.28 以上**が必要 | 3.22 で失敗することを確認 |
| 1.4 のサンプルが使える | 関数の形が変わった(`ecx_` と、最初の引数) | ソース |
| 「OP にならない」という表示は、OP の問題 | SAFEOP に上がる手前で止まっていても、同じ表示になる | 仮想スレーブで実行([記録](../debug/startup.md#safeop-に上がらない)) |

## ethercat_driver_ros2 (`fb02989`)

| 思いやすいこと | 実際 | 確かめ方 |
|---|---|---|
| 起動に失敗すれば、エラーで終わる | 全台がそろうまで、**無限に待つ** | ソース([引用](../master/ros2.md#起動したまま先に進まない)) |
| 周期は、コントローラーの `update_rate` で決まる | DC の周期は `control_frequency`。書かないと 100 Hz | ソース |
| DC に渡す時刻は 1 種類 | 起動の前は `CLOCK_MONOTONIC`、周期の中は `CLOCK_REALTIME` | ソース([引用](../master/ros2.md#動いているのに時々同期エラーになる)) |

## 名前がまぎらわしいもの

| 名前 | 注意 |
|---|---|
| `0x002D` No Sync Error | 「同期エラーなし」ではなく、「同期の合図がない」 |
| RxPDO / TxPDO | スレーブから見た向き |
| `OP` と Operation enabled | 通信の状態と、モーターの状態。別のもの |
| `ethercat` の位置と SOEM の番号 | IgH は 0 から、SOEM は 1 から数える |
| `0x1C32:0B` と `:0C` | 資料によって、名前の付け方が違う |
