#!/data/data/com.termux/files/usr/bin/bash
# Henter siste kjokken.py fra GitHub, sjekker den og starter kjokkenskjermen paa nytt.
set -e
API=https://api.github.com/repos/andersodenes-blip/kjokkenskjerm/contents
NY=~/kjokken/ny.py
mkdir -p ~/kjokken
echo "Henter siste versjon ..."
curl -fsSL -H "Accept: application/vnd.github.raw" "$API/kjokken.py" -o "$NY"
if ! python -c "import sys; compile(open(sys.argv[1], encoding='utf-8').read(), 'kjokken.py', 'exec')" "$NY"; then
  rm -f "$NY"; echo "Filen var ufullstendig. Beholder den gamle."; exit 1
fi
[ -f ~/kjokken/kjokken.py ] && cp ~/kjokken/kjokken.py ~/kjokken/forrige.py
mv "$NY" ~/kjokken/kjokken.py
if curl -fsSL -H "Accept: application/vnd.github.raw" "$API/start.sh" -o ~/start-ny.sh && bash -n ~/start-ny.sh; then
  [ -f ~/start.sh ] && cp ~/start.sh ~/start-forrige.sh
  chmod +x ~/start-ny.sh && mv ~/start-ny.sh ~/start.sh
fi
echo "Oppdatert. Starter ..."
exec ~/start.sh
