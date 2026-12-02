# perf.sh <log> <secs> args...
SC="/Users/soomro/Desktop/Projects/GTA Pakistan/build/check"; mkdir -p "$SC"; L=$1; T=$2; shift 2
~/Desktop/JinnistanGame/Mac/Jinnistan.app/Contents/MacOS/Jinnistan -windowed -ResX=1280 -ResY=720 -JinnPerf "$@" > "$SC/$L.log" 2>&1 & P=$!
perl -e "sleep $T"; grep -E 'jinn-perf' "$SC/$L.log" | tail -4 | cut -c1-110; kill $P; perl -e 'sleep 5'
