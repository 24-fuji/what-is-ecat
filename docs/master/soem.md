# SOEM を使う

SOEM (Simple Open EtherCAT Master) は、アプリケーションに組み込むライブラリーです。このページは **2.0.1** をもとにしています。

## 導入

CMake 3.28 以上が必要です。

```bash
git clone -b v2.0.1 https://github.com/OpenEtherCATsociety/SOEM.git
cmake -S SOEM -B SOEM/build
cmake --build SOEM/build
sudo ./SOEM/build/samples/slaveinfo/slaveinfo eth0
```

Ubuntu 22.04 などの CMake は 3.28 より古いので、新しい CMake を入れます(例: `pip install cmake`)。

> 1.4 までの記事に多い `ec_init()`、`ec_slave[]` という書き方は、2.0 では `ecx_init(&ctx, …)`、`ctx.slavelist[]` です。古いサンプルは、そのままではコンパイルできません。

## 最初に使うサンプル

| サンプル | 使いみち |
|---|---|
| `slaveinfo eth0` | 台数、名前、SM、FMMU |
| `slaveinfo eth0 -map` | 上に加えて、PDO の並び |
| `slaveinfo eth0 -sdo` | オブジェクト辞書の一覧 |
| `ec_sample eth0` | 1 ms 周期で OP に上げ、WKC を表示する |

**実機がなくても**、仮想スレーブにつないで試せます。

```bash
cd examples/python
./run_virtual.sh /path/to/SOEM/build/samples/slaveinfo/slaveinfo veth0 -map
```

## 診断プログラム

このリポジトリの [`examples/soem/ecat_diag`](../../examples/soem/ecat_diag/ecat_diag.c) は、状態とエラーカウンターを一度に見るプログラムです。

```bash
cmake -S examples/soem/ecat_diag -B /tmp/ecat_diag -DSOEM_DIR=/path/to/SOEM
cmake --build /tmp/ecat_diag
sudo /tmp/ecat_diag/ecat_diag eth0        # 読むだけ(PREOP まで)
sudo /tmp/ecat_diag/ecat_diag eth0 10     # OP で 10 秒通信し、WKC を数える
```

SOEM は、起動のときにエラーカウンターを**消します**([説明](../reference/registers.md#エラーカウンター))。そのため、表示されるのは「このプログラムを動かしている間」の数です。秒数を付けて、症状が出る間、動かしてください。

仮想スレーブで、3 台目の入口に 1 % のノイズを入れて実行した結果です。

```text
4 slaves

expected WKC 6, output 9 bytes, input 9 bytes
cycles 3000: ok 2967, wkc mismatch 0, no frame 33, worst wakeup delay 2140 us

  1  0x1001  state 0x08  AL 0x0000 No error                      SIM-COUPLER
  2  0x1002  state 0x08  AL 0x0000 No error                      SIM-DI8
  3  0x1003  state 0x08  AL 0x0000 No error                      SIM-DO8
  4  0x1004  state 0x08  AL 0x0000 No error                      SIM-DRIVE

  #  port: CRC/PHY/FWD/LOST ...                                   PU PDI  WD
  1  0:  0/  0/  0/  0  1:  0/  0/  0/  0  2:  0/  0/  0/  0  3:  0/  0/  0/  0    0   0   0
  2  0:  0/  0/  0/  0  1:  0/  0/  0/  0  2:  0/  0/  0/  0  3:  0/  0/  0/  0    0   0   0
  3  0: 41/ 41/  0/  0  1:  0/  0/  0/  0  2:  0/  0/  0/  0  3:  0/  0/  0/  0   41   0   0
  4  0:  0/  0/ 41/  0  1:  0/  0/  0/  0  2:  0/  0/  0/  0  3:  0/  0/  0/  0   41   0   0
```

読み取れることは 3 つです。

1. `wkc mismatch 0`、`no frame 33`: 応えないスレーブはいない。フレームが失われている。
2. 3 台目のポート 0 だけ CRC が 41: 2 台目と 3 台目の間が怪しい。
3. 4 台目の FWD も 41 だが、これは 3 台目が付けた印。4 台目の周りは疑わなくてよい。

33 と 41 が違うのは、数える範囲が違うからです。`no frame` は 3000 回の周期通信だけ、CRC は起動や状態の確認のフレームも含みます。

別の実行では、ノイズを入れていないのに、2000 周期のうち 10 回、時間内に戻りませんでした。そのときの `worst wakeup delay` は約 13 ms です。リアルタイム設定をしていない PC (WSL2) で動かしたためと考えています。**CRC が 0 のままフレームが失われたら、PC 側を疑う**、という例です。

## 戻り値の読み方

| 値 | 意味 |
|---|---|
| 正の数 | WKC |
| 0 | 戻ったが、誰も応えなかった |
| -1 `EC_NOFRAME` | **戻ってこなかった** |
| -5 `EC_TIMEOUT` | 待っても終わらなかった |

`ecx_receive_processdata()` は、複数に分けたフレームの WKC を合計して返します。1 つでも届けば -1 にはなりません。

## 見張りは自分で書く

SOEM は、落ちたスレーブを自動では戻しません。サンプル `ec_sample.c` の `ecatcheck()` が、手本になります。

| 見つけた状態 | サンプルの対応 |
|---|---|
| SAFEOP + エラー | 確認 (ACK) する |
| SAFEOP | OP を要求する |
| それより下 | `ecx_reconfig_slave()` で設定し直す |
| 応えない | 「lost」と記録し、入力を 0 にし、`ecx_recover_slave()` を試す |

出典: [`samples/ec_sample/ec_sample.c` L121–L141](https://github.com/OpenEtherCATsociety/SOEM/blob/v2.0.1/samples/ec_sample/ec_sample.c#L121-L141)

```c
if (slave->state == (EC_STATE_SAFE_OP + EC_STATE_ERROR))
{
   printf("ERROR : slave %d is in SAFE_OP + ERROR, attempting ack.\n", slaveix);
   slave->state = (EC_STATE_SAFE_OP + EC_STATE_ACK);
   ecx_writestate(&ctx, slaveix);
}
else if (slave->state == EC_STATE_SAFE_OP)
{
   printf("WARNING : slave %d is in SAFE_OP, change to OPERATIONAL.\n", slaveix);
   slave->state = EC_STATE_OPERATIONAL;
   if (slave->mbxhandlerstate == ECT_MBXH_LOST) slave->mbxhandlerstate = ECT_MBXH_CYCLIC;
   ecx_writestate(&ctx, slaveix);
}
else if (slave->state > EC_STATE_NONE)
{
   if (ecx_reconfig_slave(&ctx, slaveix, EC_TIMEOUTMON) >= EC_STATE_PRE_OP)
   {
      slave->islost = FALSE;
      printf("MESSAGE : slave %d reconfigured\n", slaveix);
   }
}
```

自動で戻す処理は便利ですが、**モーターが勝手に動き出さない**ように、上の層(CiA 402 の状態や軌道)は、別に止めておきます。

## よくある間違い

| 間違い | 症状 |
|---|---|
| root でない | `ecx_init()` が 0 を返す。`No socket connection` など |
| `ecx_config_init()` の後、`slavecount` を見ない | 0 台のまま進み、後で落ちる |
| `IOmap` が小さい | メモリーを壊す |
| 1 つのプログラムの中で、周期スレッドとほかのスレッドが同時にメールボックスを使う | SDO の返事が入れ替わる。2.0 ではサンプルの `ecx_mbxhandler()` の形を使う |
| エラーの一覧を読まない | 理由が分からない。`ecx_elist2string()` を使う |
