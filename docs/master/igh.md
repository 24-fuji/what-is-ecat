# IgH を使う

IgH EtherCAT Master は、Linux のカーネルの中で動くマスターです。アプリケーションは、ライブラリー `libethercat` を通して使います。このページは 1.6.14(`stable-1.6` のコミット `4e69dfe`)をもとにしています。

## 導入

公式の手順の要約です。

```bash
git clone -b stable-1.6 https://gitlab.com/etherlab.org/ethercat.git
cd ethercat
./bootstrap
./configure --sysconfdir=/etc
make all modules
sudo make modules_install install
sudo depmod
```

`--prefix` を指定しなければ、`/usr/local` に入ります(版や手順書によっては `/usr/local/etherlab` や `/opt/etherlab`)。`ethercat` コマンドが見つからないときは、`bin` を `PATH` に入れます。

### 設定ファイル

`/etc/ethercat.conf` の 3 か所を決めます。

```bash
MASTER0_DEVICE="xx:xx:xx:xx:xx:xx"   # EtherCAT に使う NIC の MAC アドレスか名前
DEVICE_MODULES="generic"             # ドライバー
UPDOWN_INTERFACES="enp3s0"           # generic を使うなら、起動時に UP にする NIC
```

`generic` では、NIC が `UP` になっていないと、**全部のフレームがタイムアウト**します。設定ファイルのコメントにも書いてある、よくある原因です。

専用ドライバー(`igb`、`e1000e` など)は揺れが小さい代わりに、対応するカーネルの版が決まっています。まず `generic` で動かしてから考えます。

### 起動と権限

```bash
sudo systemctl start ethercat
ls -l /dev/EtherCAT0
ethercat master
```

一般のユーザーで使うには、`udev` の規則で権限を付けます。

```bash
echo 'KERNEL=="EtherCAT[0-9]*", MODE="0664"' | sudo tee /etc/udev/rules.d/99-EtherCAT.rules
```

`0664` では、所有グループ以外は読むだけです。アプリケーションを動かすユーザーには、グループの設定も必要です。

## つまずいたとき

| 症状 | 確認すること |
|---|---|
| `Failed to open /dev/EtherCAT0` に近い表示 | サービスが動いているか、権限があるか |
| 起動時に `No network cards for EtherCAT specified` | `MASTER0_DEVICE` が空 |
| `ethercat master` で `waiting...` | 設定した MAC が実物と違う、ドライバーが NIC をつかめていない |
| `Link: DOWN` | ケーブル、相手の電源。`generic` なら NIC が UP か |
| カーネルの更新の後、動かなくなった | モジュールをビルドし直す。`uname -r` と `modinfo ec_master` を比べる |
| `modprobe` が `Key was rejected` と言う | Secure Boot。モジュールに署名するか、設定を見直す |
| アプリケーションで `ecrt_request_master()` が NULL | ほかのプログラムが使っている |

## ログを読む

IgH は、カーネルのログに記録します。

```bash
sudo dmesg -wT | grep EtherCAT      # 流しながら見る
journalctl -k -b | grep EtherCAT    # 今回の起動から全部
```

行の始まりが、`EtherCAT 0:` ならマスター 0、`EtherCAT 0-3:` ならマスター 0 の位置 3 のスレーブです。意味は[IgH のログ一覧](../reference/igh-messages.md)にあります。

もっと詳しく出すには、調べる間だけレベルを上げます。

```bash
ethercat debug 1      # 終わったら 0 に戻す
```

レベル 2 は、全フレームの中身を出します。ログがあふれて、周期まで乱れるので、普段は使いません。

## 周期のプログラム

最小に近い例が [`examples/igh/cyclic/main.c`](../../examples/igh/cyclic/main.c) にあります。ドライブ 1 台を、今の位置に止め続けるだけのプログラムです。

```bash
cmake -S examples/igh/cyclic -B /tmp/ecat_cyclic -DCMAKE_PREFIX_PATH=/usr/local/etherlab
cmake --build /tmp/ecat_cyclic
```

> この例は、**コンパイルだけ**確かめてあります。実機では動かしていません。識別番号、PDO、`AssignActivate` を装置に合わせ、安全を確かめてから使ってください。

### 呼ぶ順番

```text
起動時:  request_master → create_domain → slave_config → config_pdos
         → reg_pdo_entry_list → config_dc → activate → domain_data
毎周期:  application_time → receive → domain_process → (計算) →
         sync_reference_clock → sync_slave_clocks → domain_queue → send
```

| 間違い | 症状 |
|---|---|
| `ecrt_domain_process()` を忘れた | WKC がいつも 0 に見える |
| `ecrt_domain_queue()` を忘れた | プロセスデータが送られない |
| `activate` の後、周期を始めるのが遅い | OP に上がらない。DC の位相が合わない |
| `activate` の前に `domain_data` を呼んだ | NULL が返る |
| 書き込むときに、範囲やビットを間違えた | 隣の PDO を壊す |

### 状態の見方

| 関数 | 分かること |
|---|---|
| `ecrt_master_state()` | リンク、応えた台数、全台の状態の OR |
| `ecrt_domain_state()` | WKC と、揃っているか |
| `ecrt_slave_config_state()` | その 1 台が、つながっているか、OP か |

3 つを毎周期読み、**変わったときだけ**記録します。例のプログラムの `report()` がその形です。
