# 用語集

五十音と ABC の順ではなく、**一緒に覚えるとよい順**に並べています。

## 通信

| 言葉 | 意味 | ページ |
|---|---|---|
| マスター | 通信を始める唯一の機器。普通は PC | [考え方](../basics/concepts.md) |
| スレーブ | フレームを通しながら、読み書きする機器 | 同上 |
| ESC | EtherCAT Slave Controller。スレーブの中の専用の回路 | 同上 |
| フレーム | Ethernet で一度に送るデータのまとまり | [フレーム](../protocol/frame.md) |
| データグラム | フレームの中の、命令 1 つ分 | 同上 |
| WKC | ワーキングカウンター。応えたスレーブの分だけ増える数 | [WKC](../protocol/working-counter.md) |
| LRW、FPRD、BRD など | 命令の種類 | [命令](../protocol/commands.md) |
| 局アドレス | マスターが起動のときに付ける番号 | 同上 |
| 別名 (alias) | EEPROM に書いた、消えない番号 | 同上 |
| FMMU | 全体のアドレスと、スレーブの中の場所の対応表 | [FMMU](../protocol/fmmu.md) |
| SM | SyncManager。読み書きがぶつからないようにする門番 | [SyncManager](../protocol/sync-manager.md) |
| CRC、FCS | フレームが壊れていないかを調べる値 | [リンク](../debug/link.md) |
| 冗長化 | 最後のスレーブから PC へも線を戻し、1 か所の断線に耐える | — |

## 状態

| 言葉 | 意味 | ページ |
|---|---|---|
| INIT / PREOP / SAFEOP / OP | スレーブの通信の状態 | [状態](../state/README.md) |
| AL Status / AL Status Code | 今の状態と、失敗の理由 | [番号](al-status-codes.md) |
| ACK | エラーを確認したと伝えること | [状態](../state/README.md) |
| ウォッチドッグ | 出力が届かなくなったら、安全側に落とす仕組み | [ウォッチドッグ](../state/watchdog.md) |

## データ

| 言葉 | 意味 | ページ |
|---|---|---|
| PDO | 毎周期やり取りするデータ | [PDO](../data/pdo.md) |
| SDO | 必要なときに、1 つずつ読み書きする方法 | [SDO](../data/sdo.md) |
| オブジェクト辞書 | スレーブの設定と値の一覧表 | [データの種類](../data/README.md) |
| CoE | CANopen の仕組みを、EtherCAT で運ぶもの | [SDO](../data/sdo.md) |
| SII | スレーブの EEPROM の情報 | [SII と ESI](../data/sii-and-esi.md) |
| ESI | スレーブを説明する XML ファイル | 同上 |
| ドメイン | IgH で、一緒に送るプロセスデータのまとまり | [IgH](../master/igh.md) |

## 時刻

| 言葉 | 意味 | ページ |
|---|---|---|
| DC | 分散クロック。全台の時計を合わせる仕組み | [DC](../dc/README.md) |
| SYNC0 | 合わせた時計から作る、「今だ」という合図 | 同上 |
| シフト時間 | SYNC0 を、周期の境目からずらす時間 | [ずらす時間](../dc/tuning.md) |
| ジッター | 周期の揺れ | [リアルタイム](../master/realtime.md) |
| ppm | 100 万分の 1。時計の速さの差を表す | [理論](../basics/theory.md) |
| PLL | 相手の時計に、自分の速さを合わせ続ける仕組み | 同上 |
| PREEMPT_RT | Linux を、時刻を守るように変える仕組み | [リアルタイム](../master/realtime.md) |

## ドライブ

| 言葉 | 意味 | ページ |
|---|---|---|
| CiA 402 | サーボドライブの共通のルール | [CiA 402](../cia402/README.md) |
| controlword / statusword | 状態を変える命令 / 今の状態 | 同上 |
| CSP / CSV / CST | 毎周期、位置 / 速度 / トルクを渡すモード | [モード](../cia402/modes.md) |
| Fault | ドライブが異常で止まった状態 | [ドライブ](../debug/drive.md) |
| STO | 安全のために、モーターの力を断つ機能 | 同上 |
| 偏差 | 目標と現在の差 | 同上 |
