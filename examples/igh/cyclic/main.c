/* IgH EtherCAT Master の最小に近い周期プログラム。CiA 402 のドライブ 1 台を CSP で「その場に止める」。
 *
 * 使う前に、下の定数を `ethercat slaves -v` と `ethercat pdos` の表示に合わせる。
 * 目標位置には、いつも現在位置を入れる。それでもサーボは入るので、
 * 非常停止を手元に置き、軸が動いても危なくない状態で試す。
 *
 * このファイルはコンパイルだけ確かめてある。実機では動かしていない。
 */
#include <errno.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>

#include <ecrt.h>

#define VENDOR_ID    0x00000000 /* ここを変える */
#define PRODUCT_CODE 0x00000000 /* ここを変える */
#define POSITION     0, 0       /* 別名 (alias)、位置 */
#define CYCLE_NS     1000000
#define NSEC         1000000000LL

static ec_pdo_entry_info_t rx_entries[] = {{0x6040, 0, 16}, {0x607A, 0, 32}, {0x6060, 0, 8}};
static ec_pdo_entry_info_t tx_entries[] = {{0x6041, 0, 16}, {0x6064, 0, 32}, {0x6061, 0, 8}};
static ec_pdo_info_t rx_pdos[] = {{0x1600, 3, rx_entries}};
static ec_pdo_info_t tx_pdos[] = {{0x1A00, 3, tx_entries}};
static ec_sync_info_t syncs[] = {
    {2, EC_DIR_OUTPUT, 1, rx_pdos, EC_WD_ENABLE},
    {3, EC_DIR_INPUT, 1, tx_pdos, EC_WD_DISABLE},
    {0xff}};

static volatile sig_atomic_t running = 1;
static void stop(int sig) { (void) sig; running = 0; }

static int64_t to_ns(const struct timespec *t) { return t->tv_sec * NSEC + t->tv_nsec; }

/* 変わったときだけ表示する。毎周期 printf すると、それ自体が遅れの原因になる */
static void report(ec_master_t *master, ec_domain_t *domain, ec_slave_config_t *sc)
{
    static ec_master_state_t ms0;
    static ec_domain_state_t ds0;
    static ec_slave_config_state_t ss0;
    ec_master_state_t ms = {0};
    ec_domain_state_t ds = {0};
    ec_slave_config_state_t ss = {0};

    ecrt_master_state(master, &ms);
    ecrt_domain_state(domain, &ds);
    ecrt_slave_config_state(sc, &ss);
    if (ms.slaves_responding != ms0.slaves_responding || ms.al_states != ms0.al_states || ms.link_up != ms0.link_up)
        printf("master: link %s, %u slaves, AL states 0x%X\n", ms.link_up ? "up" : "DOWN", ms.slaves_responding, ms.al_states);
    if (ds.working_counter != ds0.working_counter || ds.wc_state != ds0.wc_state)
        printf("domain: WC %u, %s\n", ds.working_counter,
               ds.wc_state == EC_WC_COMPLETE ? "complete" : ds.wc_state == EC_WC_ZERO ? "ZERO" : "INCOMPLETE");
    if (ss.online != ss0.online || ss.operational != ss0.operational || ss.al_state != ss0.al_state)
        printf("slave: %s, AL 0x%X, %s\n", ss.online ? "online" : "OFFLINE", ss.al_state, ss.operational ? "OP" : "not OP");
    ms0 = ms;
    ds0 = ds;
    ss0 = ss;
}

/* statusword を見て、次の controlword を決める。docs/cia402/README.md の表と同じ */
static uint16_t next_control(uint16_t status)
{
    static int reset;
    if ((status & 0x4F) == 0x08) { /* Fault: ビット 7 の立ち上がりを、ゆっくり作る */
        reset = (reset + 1) % 1000;
        return reset < 500 ? 0x0000 : 0x0080;
    }
    if ((status & 0x4F) == 0x40) return 0x0006; /* Switch on disabled */
    if ((status & 0x6F) == 0x21) return 0x0007; /* Ready to switch on */
    if ((status & 0x6F) == 0x23) return 0x000F; /* Switched on */
    if ((status & 0x6F) == 0x27) return 0x000F; /* Operation enabled */
    return 0x0000;
}

int main(void)
{
    unsigned off_control, off_target, off_mode, off_status, off_position;

    ec_master_t *master = ecrt_request_master(0);
    if (!master) {
        fprintf(stderr, "マスターを確保できない。ほかのプログラムが使っていないか、モジュールが動いているか\n");
        return 1;
    }
    ec_domain_t *domain = ecrt_master_create_domain(master);
    ec_slave_config_t *sc = ecrt_master_slave_config(master, POSITION, VENDOR_ID, PRODUCT_CODE);
    if (!domain || !sc || ecrt_slave_config_pdos(sc, EC_END, syncs)) {
        fprintf(stderr, "設定に失敗。詳しくは dmesg\n");
        return 1;
    }
    ec_pdo_entry_reg_t regs[] = {
        {POSITION, VENDOR_ID, PRODUCT_CODE, 0x6040, 0, &off_control},
        {POSITION, VENDOR_ID, PRODUCT_CODE, 0x607A, 0, &off_target},
        {POSITION, VENDOR_ID, PRODUCT_CODE, 0x6060, 0, &off_mode},
        {POSITION, VENDOR_ID, PRODUCT_CODE, 0x6041, 0, &off_status},
        {POSITION, VENDOR_ID, PRODUCT_CODE, 0x6064, 0, &off_position},
        {0}};
    if (ecrt_domain_reg_pdo_entry_list(domain, regs)) {
        fprintf(stderr, "PDO の登録に失敗。定数が装置と合っているか\n");
        return 1;
    }
    /* AssignActivate (0x0300) は装置の ESI で決まる。必ず確かめる */
    ecrt_slave_config_dc(sc, 0x0300, CYCLE_NS, CYCLE_NS / 2, 0, 0);

    if (ecrt_master_activate(master)) {
        fprintf(stderr, "activate に失敗。詳しくは dmesg\n");
        return 1;
    }
    uint8_t *pd = ecrt_domain_data(domain);
    if (mlockall(MCL_CURRENT | MCL_FUTURE)) perror("mlockall");
    signal(SIGINT, stop);
    signal(SIGTERM, stop);

    struct timespec next;
    clock_gettime(CLOCK_MONOTONIC, &next);
    while (running) {
        int64_t t = to_ns(&next) + CYCLE_NS;
        next.tv_sec = t / NSEC;
        next.tv_nsec = t % NSEC;
        while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL) == EINTR && running) {}

        ecrt_master_application_time(master, (uint64_t) t);
        ecrt_master_receive(master); /* 前の周期で送ったフレームを受け取る */
        ecrt_domain_process(domain); /* WKC を調べる */
        report(master, domain, sc);

        uint16_t status = EC_READ_U16(pd + off_status);
        EC_WRITE_S32(pd + off_target, EC_READ_S32(pd + off_position)); /* その場に止める */
        EC_WRITE_S8(pd + off_mode, 8);                                /* CSP */
        EC_WRITE_U16(pd + off_control, next_control(status));

        ecrt_master_sync_reference_clock(master);
        ecrt_master_sync_slave_clocks(master);
        ecrt_domain_queue(domain);
        ecrt_master_send(master);
    }
    ecrt_release_master(master);
    return 0;
}
