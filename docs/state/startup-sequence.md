# 起動の順序

マスターは、各段階で決まった設定をしてから、次の状態を要求します。**どの段階で止まったか**が分かれば、見るべき設定が決まります。

## 全体の流れ

| 段階 | マスターがすること | 失敗したときの代表的な症状 |
|---|---|---|
| 0 | BRD で台数を数える | 台数が 0、または足りない → [リンクの不具合](../debug/link.md) |
| 1 | 局アドレスを配り、EEPROM ([SII](../data/sii-and-esi.md)) を読む | 名前や番号が 0、`Failed to fetch SII contents` |
| 2 | SM0・SM1 を設定し、**PREOP** を要求 | `0x0016` |
| 3 | [SDO](../data/sdo.md) でパラメーターを書く | `SDO configuration failed`、abort コード |
| 4 | [PDO](../data/pdo.md) の割り当てを書く | `PDO configuration failed` |
| 5 | SM2・SM3、FMMU を設定 | `0x001D`、`0x001E` |
| 6 | [DC](../dc/README.md) と SYNC0 を設定 | `0x0030`、`0x0035`、`0x0036` |
| 7 | **SAFEOP** を要求 | 上の 5、6 の番号がここで出る |
| 8 | 周期通信を始め、**OP** を要求 | `0x0019`、`0x001B`、`0x002C`、`0x0032` |

段階 5、6 の間違いは、設定した瞬間ではなく **SAFEOP を要求したとき**に分かります。スレーブが、そこでまとめて点検するからです。

## IgH の場合

IgH は、`ecrt_master_activate()` の後、スレーブごとに次の順で進めます(`master/fsm_slave_config.c`)。

1. INIT にし、FMMU と SM を消す
2. メールボックスの SM を設定し、PREOP へ
3. `ecrt_slave_config_sdo*()` で登録した SDO を書く
4. PDO の割り当てとマッピングを書く
5. ウォッチドッグ、SM2・SM3、FMMU を設定する
6. DC の周期を書き、時計が合うのを待って、SYNC0 を始める
7. SAFEOP へ、続けて OP へ

順番から分かることが 2 つあります。

- 登録した SDO は、**PDO の設定より先に**書かれます。
- 6 の「時計が合うのを待つ」には、最長 5 秒かかります。差が 10 µs 以下にならないと `Slave did not sync after … ms.` と警告して、先へ進みます。

### 拒否されたときの記録

出典: [`master/fsm_change.c` L330–L334](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_change.c#L330-334)

```c
EC_SLAVE_ERR(slave, "Failed to set %s state, slave refused state"
        " change (%s).\n", req_state, cur_state);

ec_fsm_change_state_start_code(fsm);
return;
```

この後、`0x0134` を読んで理由を出します。カーネルのログ (`dmesg`) には、次の組で出ます。

```text
EtherCAT ERROR 0-0: Failed to set SAFEOP state, slave refused state change (PREOP + ERROR).
EtherCAT ERROR 0-0: AL status message 0x001D: "Invalid output configuration".
```

`0-0` は「マスター 0 の、位置 0 のスレーブ」です。1 行目が**どの段階か**、2 行目が**理由**です。(この例は、ソースの書式から組み立てたもので、実機の記録ではありません。)

`Timeout after … ms while setting state` なら、スレーブは拒否もしていません。装置のプログラムが応えていないか、時間がかかっています。

## SOEM の場合

SOEM は、自分のプログラムで進めます。最小の流れは次のとおりです。動く全体は [`examples/soem/ecat_diag/ecat_diag.c`](../../examples/soem/ecat_diag/ecat_diag.c) にあります。

```c
ecx_init(&ctx, "eth0");                    /* NIC を開く */
ecx_config_init(&ctx);                     /* 台数、局アドレス、SII。PREOP を要求 */
ecx_config_map_group(&ctx, iomap, 0);      /* PDO を読み、SM と FMMU を設定。SAFEOP を要求 */
ecx_configdc(&ctx);                        /* 時計を合わせる */
ecx_statecheck(&ctx, 0, EC_STATE_SAFE_OP, EC_TIMEOUTSTATE * 4);
ecx_send_processdata(&ctx);                /* OP の前に、正しい出力を送っておく */
ecx_receive_processdata(&ctx, EC_TIMEOUTRET);
ctx.slavelist[0].state = EC_STATE_OPERATIONAL;
ecx_writestate(&ctx, 0);                   /* 0 は「全員」 */
/* ここで止まらず、すぐに周期通信を続ける */
```

最後の行が大事です。OP になると[ウォッチドッグ](watchdog.md)が動き出すので、`ecx_statecheck()` で OP を長く待っている間に、時間切れになることがあります。**待ちながらも送り続けます**。

パラメーターを書く関数は、`ecx_config_init()` の後、`ecx_config_map_group()` の前に、`slavelist[i].PO2SOconfig` に登録します。PREOP から SAFEOP へ上がる途中で呼ばれます。

## 起動に必要な時間

スレーブの台数、SDO の数、DC の同期で変わります。10 秒ほどかかる装置もあります。上の層(ROS 2 など)のタイムアウトが短いと、正常な起動を失敗と判断します。

## 注意点

- 前回の実行が途中で終わると、スレーブは OP のまま、またはエラーのまま残ります。起動のはじめに INIT + ACK (`0x11`) を全員に書くのは、そのためです。
- 「1 回目は失敗し、2 回目は成功する」なら、装置が電源投入の後、準備できるまでに時間がかかっている可能性があります。待ち時間を入れて比べます。
