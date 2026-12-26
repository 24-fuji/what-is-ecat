#!/bin/bash
# 仮想のネットワークを作り、仮想スレーブにつないだ状態でコマンドを動かす。
#
#   ./run_virtual.sh <コマンド> [引数...]
#       コマンドの中の veth0 が、マスター側の NIC になる。
#   SIM_ARGS="--slaves coupler,drive --unplug 0@5" ./run_virtual.sh slaveinfo veth0
#   PCAP=out.pcap ./run_virtual.sh ...      通信を記録する (仮想スレーブが書き出す)
#
# 新しい名前空間 (unshare) の中で動くので、root でなくてもよく、本物の NIC には触らない。
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [ "${1:-}" != "--inside" ]; then
  [ $# -gt 0 ] || { sed -n '2,10p' "$0"; exit 2; }
  exec unshare --user --map-root-user --net "$here/run_virtual.sh" --inside "$@"
fi
shift
ip link add veth0 type veth peer name veth1
for i in veth0 veth1; do
  sysctl -qw "net.ipv6.conf.$i.disable_ipv6=1" 2>/dev/null || true
  ip link set "$i" up
done
# shellcheck disable=SC2086
python3 "$here/ecat_sim.py" --iface veth1 ${SIM_ARGS:-} ${PCAP:+--pcap "$PCAP"} >"${SIM_LOG:-/dev/stderr}" &
sim=$!
trap 'kill "$sim" 2>/dev/null || true; wait 2>/dev/null || true' EXIT
sleep 0.7
"$@"
