#!/data/data/com.termux/files/usr/bin/bash
# Starter serveren og holder kjokkensiden paa Nest Hub-en.
# Finner skjermen paa navn, saa det gjor ikke noe om den faar ny IP-adresse.
# Kan kjores i en ny Termux-okt: den stopper selv det som kjorer fra for.
for p in $(pgrep -f 'start\.sh'); do [ "$p" != "$$" ] && [ "$p" != "$PPID" ] && kill "$p" 2>/dev/null; done
pkill -f 'python.*kjokken\.py' 2>/dev/null
command -v termux-wake-lock >/dev/null && termux-wake-lock
sleep 1
(cd ~/kjokken && exec python kjokken.py >server.log 2>&1) &
V=""
for i in 1 2 3 4 5 6 7 8 9 10; do
  sleep 1
  V=$(curl -s --noproxy '*' -m 2 http://127.0.0.1:8090/api/version | sed -n 's/.*"version": "\([^"]*\)".*/\1/p')
  [ -n "$V" ] && break
done
if [ -z "$V" ]; then
  echo "FEIL: Kjokkenserveren startet ikke. Send skjermbilde av dette:"
  tail -5 ~/kjokken/server.log
  exit 1
fi
echo "Versjon: $V"

HUB=$(cat ~/.hub 2>/dev/null)
min_ip() { python -c "import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('8.8.8.8',80));print(s.getsockname()[0])" 2>/dev/null; }
finn_hub() {
  local ny
  SCAN=$(catt scan 2>/dev/null)
  ny=$(echo "$SCAN" | grep -i 'kj.*kken' | grep -i 'hub' | grep -oE '^[0-9]+(\.[0-9]+){3}' | head -1)
  [ -n "$ny" ] || return 1
  [ "$ny" = "$HUB" ] || echo "Fant kjokkenskjermen paa $ny"
  HUB=$ny; echo "$HUB" > ~/.hub
}
vis() { [ -n "$HUB" ] && IP=$(min_ip) && [ -n "$IP" ] && catt -d "$HUB" cast_site "http://$IP:8090/?v=$(date +%s)" 2>/dev/null; }

# Lukker den gamle siden foerst, saa skjermen ikke blir hengende paa den
[ -n "$HUB" ] && catt -d "$HUB" stop >/dev/null 2>&1
echo "Oppsett fra mobilen: http://$(min_ip):8090/admin"
n=0
until vis || { finn_hub && vis; }; do
  n=$((n+1))
  if [ $n = 1 ]; then
    echo "Finner ikke kjokkenskjermen ennaa. Prover igjen av meg selv."
    echo "Enheter jeg ser naa:"; echo "${SCAN:-ingen}"
  fi
  sleep 15
done
echo "Kjokkenskjermen er i gang."

while true; do
  sleep 60
  if INFO=$(catt -d "$HUB" info 2>/dev/null); then
    echo "$INFO" | grep -qiE 'Backdrop|display_name: None' && vis >/dev/null
  else
    finn_hub
  fi
done
