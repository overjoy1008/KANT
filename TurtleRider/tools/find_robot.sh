#!/bin/bash
# 조종 PC에서 실행: 같은 Wi-Fi에 붙은 Raspberry Pi(로봇)를 찾습니다. (가이드 2.3.2)
# 이름(tb3-01.local)으로 접속이 안 되는 Wi-Fi에서, 로봇의 주소를 모를 때 씁니다.
#
#   bash find_robot.sh                      # Raspberry Pi로 보이는 기기를 모두 보여 줍니다
#   bash find_robot.sh tb3-01               # 이름이 tb3-01인 로봇만 찾습니다
#   bash find_robot.sh 2c:cf:67:47:4d:52    # MAC 주소로도 찾을 수 있습니다
#
# 같은 Wi-Fi의 모든 주소에 ping을 한 번씩 보냅니다. 남의 Wi-Fi에서는 허락을 받고 씁니다.
set -u
WANT=$(echo "${1:-}" | tr 'A-Z' 'a-z')

# 이 PC의 Wi-Fi 주소와 대역
read -r IFACE CIDR < <(ip -4 -o addr show scope global | awk '$2 ~ /^wl/ {print $2, $4; exit}')
[ -n "${IFACE:-}" ] || { echo "Wi-Fi에 연결되어 있지 않습니다."; exit 1; }
echo "이 PC: $CIDR ($IFACE)"

# 대역 안의 모든 주소 목록 (최대 1022개까지만)
HOSTS=$(/usr/bin/python3 -c "
import ipaddress, sys
net = ipaddress.ip_interface(sys.argv[1]).network
if net.num_addresses > 1024:
    sys.exit('대역이 너무 큽니다: %s' % net)
print(' '.join(str(h) for h in net.hosts()))
" "$CIDR") || exit 1

echo "찾는 중... (10초쯤 걸립니다)"
for ip in $HOSTS; do
  ping -c 1 -W 1 "$ip" >/dev/null 2>&1 &
done
wait

# Raspberry Pi의 MAC 주소 앞자리
PI='2c:cf:67|d8:3a:dd|dc:a6:32|e4:5f:01|88:a2:9e|b8:27:eb'
FOUND=$(ip neigh show dev "$IFACE" | awk '$2 == "lladdr" {print $1, $3}' | grep -iE " ($PI)" | sort -t. -k4 -n)
if [ -z "$FOUND" ]; then
  echo "Raspberry Pi를 찾지 못했습니다. 로봇이 켜진 지 1분이 지났는지, 같은 Wi-Fi인지 봅니다."
  exit 1
fi

HIT=0
ROWS=""
while read -r ip mac; do
  # 기기에 직접 이름을 물어봅니다. Wi-Fi가 이름 찾기를 막아도 이 방법은 됩니다.
  name=$(dig +short +time=2 +tries=1 -p 5353 @"$ip" -x "$ip" 2>/dev/null | head -1 | sed 's/\.local\.$//')
  case "$name" in *" "*|"") name="?" ;; esac
  note=""
  # 전에 접속한 적이 있는 로봇이면, 저장된 SSH 호스트 키와 같은지 봅니다
  key=$(ssh-keyscan -T 3 -t ed25519 "$ip" 2>/dev/null | awk '{print $3}')
  if [ -n "$key" ] && grep -qF "$key" ~/.ssh/known_hosts 2>/dev/null; then
    note="전에 접속한 로봇"
  fi
  if [ -n "$WANT" ]; then
    [ "$mac" = "$WANT" ] || [ "$name" = "$WANT" ] || continue
  fi
  HIT=$((HIT + 1))
  ROWS="$ROWS$(printf '%-16s %-10s %-19s %s' "$ip" "$name" "$mac" "$note")"$'\n'
done <<< "$FOUND"
echo
if [ "$HIT" = 0 ]; then
  echo "$WANT 를 찾지 못했습니다. 지금 켜져 있는 로봇은 아래와 같습니다."
  echo "로봇을 켠 지 1분이 지났는지, 이름의 번호가 맞는지 봅니다."
  while read -r ip mac; do
    name=$(dig +short +time=2 +tries=1 -p 5353 @"$ip" -x "$ip" 2>/dev/null | head -1 | sed 's/\.local\.$//')
    echo "  $ip  ${name:-?}"
  done <<< "$FOUND"
  exit 1
fi
printf '%-16s %-10s %-19s %s\n' "IP" "NAME" "MAC" "NOTE"
printf '%s' "$ROWS"
