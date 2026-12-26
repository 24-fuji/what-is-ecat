/* SOEM 2.0 で書いた、読むだけに近い診断プログラム。
 *
 *   ecat_diag <NIC>          台数、状態、エラーカウンターを表示する (PREOP まで)
 *   ecat_diag <NIC> <秒>     OP まで上げて 1 ms 周期で通信し、WKC と周期の遅れを数える
 *
 * 2 つ目の形は OP に上げるので、出力は 0 になる。動く装置では、安全を確かめてから使う。
 */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "soem/soem.h"

#define CYCLE_NS 1000000

static ecx_contextt ctx;
static uint8 iomap[4096];

static void print_states(void)
{
   ecx_readstate(&ctx);
   for (int i = 1; i <= ctx.slavecount; i++)
   {
      ec_slavet *s = &ctx.slavelist[i];
      printf("%3d  0x%04X  state 0x%02X  AL 0x%04X %-28s  %s\n", i, s->configadr, s->state,
             s->ALstatuscode, ec_ALstatuscode2string(s->ALstatuscode), s->name);
   }
}

static void print_counters(void)
{
   printf("\n  #  port: CRC/PHY/FWD/LOST ...                                   PU PDI  WD\n");
   for (int i = 1; i <= ctx.slavecount; i++)
   {
      uint8 e[20] = {0}, wd = 0;
      uint16 adr = ctx.slavelist[i].configadr;
      /* 0x0300 から 0x0313 までを 1 回で読む。書くと消えるので、読むだけにする */
      if (ecx_FPRD(&ctx.port, adr, ECT_REG_RXERR, sizeof(e), e, EC_TIMEOUTRET3) != 1)
      {
         printf("%3d  no answer (WKC != 1)\n", i);
         continue;
      }
      ecx_FPRD(&ctx.port, adr, ECT_REG_WDCNT, sizeof(wd), &wd, EC_TIMEOUTRET3);
      printf("%3d", i);
      for (int p = 0; p < 4; p++)
         printf("  %d:%3u/%3u/%3u/%3u", p, e[2 * p], e[2 * p + 1], e[8 + p], e[16 + p]);
      printf("  %3u %3u %3u\n", e[12], e[13], wd);
   }
}

static void cycle_test(int seconds)
{
   ec_groupt *g = &ctx.grouplist[0];
   int expected = g->outputsWKC * 2 + g->inputsWKC;
   int cycles = seconds * 1000, good = 0, low = 0, lost = 0;
   int64_t worst = 0;
   ec_timet next, now;

   /* 期待値は SOEM が数えたもの。自分の計算と合うか確かめるとよい */
   printf("\nexpected WKC %d, output %u bytes, input %u bytes\n", expected, g->Obytes, g->Ibytes);
   ecx_statecheck(&ctx, 0, EC_STATE_SAFE_OP, EC_TIMEOUTSTATE * 4);
   ecx_send_processdata(&ctx); /* OP を要求する前に、出力を 1 回送っておく */
   ecx_receive_processdata(&ctx, EC_TIMEOUTRET);
   ctx.slavelist[0].state = EC_STATE_OPERATIONAL;
   ecx_writestate(&ctx, 0);

   osal_get_monotonic_time(&next);
   for (int i = 0; i < cycles; i++)
   {
      ec_timet step = {0, CYCLE_NS}, late;
      osal_timespecadd(&next, &step, &next);
      osal_monotonic_sleep(&next);
      osal_get_monotonic_time(&now);
      osal_timespecsub(&now, &next, &late);
      int64_t ns = (int64_t)late.tv_sec * 1000000000 + late.tv_nsec;
      if (ns > worst) worst = ns;

      ecx_send_processdata(&ctx);
      int wkc = ecx_receive_processdata(&ctx, EC_TIMEOUTRET);
      if (wkc == EC_NOFRAME) lost++;      /* 戻らなかった: ケーブル、NIC、遅れ */
      else if (wkc != expected) low++;    /* 戻ったが足りない: どれかの局が応えていない */
      else good++;
   }
   printf("cycles %d: ok %d, wkc mismatch %d, no frame %d, worst wakeup delay %" PRId64 " us\n\n",
          cycles, good, low, lost, worst / 1000);
}

int main(int argc, char *argv[])
{
   if (argc < 2)
   {
      printf("usage: ecat_diag <nic> [seconds]\n");
      return 2;
   }
   if (ecx_init(&ctx, argv[1]) <= 0)
   {
      printf("cannot open %s (root? name? link up?)\n", argv[1]);
      return 1;
   }
   if (ecx_config_init(&ctx) <= 0)
   {
      printf("no slaves found\n");
      ecx_close(&ctx);
      return 1;
   }
   printf("%d slaves\n", ctx.slavecount);
   int seconds = argc > 2 ? atoi(argv[2]) : 0;
   if (seconds > 0)
   {
      ecx_config_map_group(&ctx, iomap, 0);
      ecx_configdc(&ctx);
      cycle_test(seconds);
   }
   else
   {
      ecx_statecheck(&ctx, 0, EC_STATE_PRE_OP, EC_TIMEOUTSTATE);
   }
   print_states();
   print_counters();
   while (ecx_iserror(&ctx)) printf("%s", ecx_elist2string(&ctx));

   ctx.slavelist[0].state = EC_STATE_INIT;
   ecx_writestate(&ctx, 0);
   ecx_close(&ctx);
   return 0;
}
