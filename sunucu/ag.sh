#!/bin/bash
# Gecikme, bant genişliği ve kaybı iki yönde uygular, trafiği sayım için kopyalar.
#   ag.sh kur ARAYUZ KAYIP_YUZDE RTT_MS BANT_KBPS
#   ag.sh sil ARAYUZ
# Yalnızca 1883/TCP ve 5683/UDP (IPv4) etkilenir. Paketler netem'den ÖNCE
# o33kayit arayüzüne kopyalanır, bu yüzden düşürülen paketler de sayılır.
set -euo pipefail
is_=$1; ag=$2

sil() {
  tc qdisc del dev "$ag" clsact 2>/dev/null || true
  tc qdisc del dev "$ag" root 2>/dev/null || true
  ip link del o33gelen 2>/dev/null || true
  ip link del o33kayit 2>/dev/null || true
}

if [ "$is_" = sil ]; then sil; exit; fi
[ "$is_" = kur ] || { echo "kur veya sil" >&2; exit 2; }
kayip=$3; rtt=$4; bant=$5
sil
trap sil ERR
netem=(netem limit 1000 delay "$(awk "BEGIN{print $rtt / 2}")ms" rate "${bant}kbit")
[ "$kayip" = 0 ] || netem+=(loss random "${kayip}%")

ip link add o33kayit type dummy
ip link add o33gelen type ifb
sysctl -qw net.ipv6.conf.o33kayit.disable_ipv6=1 net.ipv6.conf.o33gelen.disable_ipv6=1
ip link set o33kayit up
ip link set o33gelen up
tc qdisc add dev "$ag" clsact
tc qdisc add dev o33gelen root handle 10: "${netem[@]}"
tc qdisc add dev "$ag" root handle 1: prio bands 4
tc qdisc add dev "$ag" parent 1:4 handle 20: "${netem[@]}"
for p in "tcp 1883" "udp 5683"; do
  set -- $p
  tc filter add dev "$ag" ingress protocol ip flower ip_proto "$1" dst_port "$2" \
    action mirred egress mirror dev o33kayit action mirred egress redirect dev o33gelen
  tc filter add dev "$ag" egress protocol ip flower ip_proto "$1" src_port "$2" \
    action mirred egress mirror dev o33kayit
  tc filter add dev "$ag" parent 1: protocol ip flower ip_proto "$1" src_port "$2" classid 1:4
done
