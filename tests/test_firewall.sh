#!/bin/bash
# Loads the real rules in a throwaway network and tries to connect. Needs root.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); a=rvA$$ b=rvB$$
trap 'jobs -p | xargs -r kill 2>/dev/null; ip netns del $a; ip netns del $b' EXIT
ip netns add $a; ip netns add $b
ip link add v0 netns $a type veth peer name v0 netns $b
ip -n $a addr add 10.9.0.1/24 dev v0; ip -n $b addr add 10.9.0.2/24 dev v0
for n in $a $b; do ip -n "$n" link set lo up; ip -n "$n" link set v0 up; done
ip netns exec $a python3 -m http.server 8000 >/dev/null 2>&1 &
ip netns exec $b python3 -m http.server 8000 >/dev/null 2>&1 &
sleep 2
try() { ip netns exec "$1" timeout 3 bash -c "exec 3<>/dev/tcp/$2/8000" 2>/dev/null; }
try $b 10.9.0.1 || { echo "FAIL: test network is broken"; exit 1; }
ip netns exec $a nft add table inet other
ip netns exec $a nft -f "$here/overlay/etc/karasuos/firewall.nft"
ip netns exec $a nft -f "$here/overlay/etc/karasuos/firewall.nft"
! try $b 10.9.0.1 || { echo "FAIL: outsider got in"; exit 1; }
try $a 10.9.0.2 || { echo "FAIL: laptop cannot reach out"; exit 1; }
try $a 127.0.0.1 || { echo "FAIL: local programs blocked"; exit 1; }
ip netns exec $a nft list tables | grep -q other || { echo "FAIL: other tables were removed"; exit 1; }
echo "firewall: incoming blocked, outgoing works, local works, other tables kept"
