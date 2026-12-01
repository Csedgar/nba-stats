"""Genera nba_stats.html con estadisticas de los ultimos 10 juegos de cada jugador y equipo.
Requisitos: py -m pip install nba_api pandas
Uso: py generar_nba.py
"""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import leaguegamelog
from nba_api.stats.static import teams as static_teams

CARPETA = Path(__file__).parent
SALIDA = Path(os.environ.get("NBA_SALIDA", CARPETA / "nba_stats.html"))
N = 10            # ultimos N juegos
MAX_DIAS = 30     # oculta jugadores sin jugar en los ultimos 30 dias


def temporada():
    h = datetime.now()
    y = h.year if h.month >= 10 else h.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def descargar(tipo, temp):
    """tipo: 'P' jugadores, 'T' equipos. Reintenta porque la API de la NBA a veces tarda."""
    for intento in range(1, 5):
        try:
            return leaguegamelog.LeagueGameLog(
                season=temp,
                player_or_team_abbreviation=tipo,
                season_type_all_star="Regular Season",
                timeout=60,
            ).get_data_frames()[0]
        except Exception as e:  # noqa: BLE001
            print(f"Intento {intento} fallo ({tipo}): {e}")
            time.sleep(5 * intento)
    sys.exit("No se pudo descargar datos de la NBA. Revisa tu conexion e intenta de nuevo.")


def main():
    temp = temporada()
    print(f"Descargando temporada {temp}...")
    jug = descargar("P", temp)
    eq = descargar("T", temp)
    if jug.empty or eq.empty:
        sys.exit("La NBA no devolvio datos para esta temporada.")

    nombres = {t["id"]: t for t in static_teams.get_teams()}
    for df in (jug, eq):
        df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"])
        df.sort_values("GAME_DATE", ascending=False, inplace=True)

    equipos = []
    for tid, g in eq.groupby("TEAM_ID"):
        u = g.head(N)
        info = nombres.get(tid, {})
        equipos.append({
            "abbr": info.get("abbreviation", g.iloc[0]["TEAM_ABBREVIATION"]),
            "name": info.get("full_name", g.iloc[0]["TEAM_ABBREVIATION"]),
            "w": int((u["WL"] == "W").sum()),
            "l": int((u["WL"] == "L").sum()),
            "pts": round(float(u["PTS"].mean()), 1),
            "opp": round(float((u["PTS"] - u["PLUS_MINUS"]).mean()), 1),
            "last": u.iloc[0]["GAME_DATE"].strftime("%d/%m"),
        })
    equipos.sort(key=lambda t: t["name"])

    limite = pd.Timestamp.now().normalize() - pd.Timedelta(days=MAX_DIAS)
    jugadores = []
    for pid, g in jug.groupby("PLAYER_ID"):
        u = g.head(N)
        if u.iloc[0]["GAME_DATE"] < limite:
            continue
        jugadores.append({
            "name": u.iloc[0]["PLAYER_NAME"],
            "team": u.iloc[0]["TEAM_ABBREVIATION"],
            "gp": int(len(u)),
            "pts": round(float(u["PTS"].mean()), 1),
            "reb": round(float(u["REB"].mean()), 1),
            "ast": round(float(u["AST"].mean()), 1),
            "min": round(float(u["MIN"].fillna(0).mean()), 1),
            "last": u.iloc[0]["GAME_DATE"].strftime("%d/%m"),
        })

    datos = {
        "temporada": temp,
        "n": N,
        "actualizado": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "teams": equipos,
        "players": jugadores,
    }
    js = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(PLANTILLA.replace("__DATA__", js), encoding="utf-8")
    print(f"Listo: {SALIDA} ({len(jugadores)} jugadores, {len(equipos)} equipos)")


PLANTILLA = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Estadísticas NBA</title>
<style>
:root{--bg:#f1f4f6;--card:#fff;--ink:#14202b;--mute:#5d6b78;--line:#d9e0e5;--acc:#0b6e99;--hi:#e8a200}
@media(prefers-color-scheme:dark){:root{--bg:#0f161c;--card:#17212a;--ink:#e6edf2;--mute:#8a9aa7;--line:#26333e;--acc:#4cb8e6;--hi:#f2b705}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:Bahnschrift,"Segoe UI",system-ui,sans-serif;line-height:1.4}
header{padding:20px 20px 0;max-width:1100px;margin:0 auto}
h1{font-size:1.6rem;margin:0;letter-spacing:.2px}
.sub{color:var(--mute);font-size:.9rem;margin-top:2px}
nav{display:flex;gap:4px;margin-top:16px;border-bottom:1px solid var(--line)}
nav button{background:none;border:0;border-bottom:3px solid transparent;color:var(--mute);font:inherit;font-size:1rem;padding:10px 14px;cursor:pointer}
nav button[aria-selected=true]{color:var(--ink);border-bottom-color:var(--acc);font-weight:600}
nav button:focus-visible,select:focus-visible,input:focus-visible,th:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
main{max-width:1100px;margin:0 auto;padding:16px 20px 40px}
.bar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
select,input{font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink)}
.wrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:6px}
table{border-collapse:collapse;width:100%;min-width:560px}
th,td{padding:9px 12px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{font-weight:600;font-size:.85rem;color:var(--mute);cursor:pointer;user-select:none;position:sticky;top:0;background:var(--card)}
th[data-on]{color:var(--acc)}
td.n{font-variant-numeric:tabular-nums}
tr:last-child td{border-bottom:0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:14px 16px}
.card h3{margin:0 0 8px;font-size:1rem}
.row{display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-top:1px solid var(--line)}
.row:first-of-type{border-top:0}
.row b{font-variant-numeric:tabular-nums}
.row.top b{color:var(--hi);font-size:1.15rem}
.sum{display:flex;gap:24px;flex-wrap:wrap}
.sum div span{display:block;color:var(--mute);font-size:.8rem}
.sum div b{font-size:1.5rem;font-variant-numeric:tabular-nums}
.vacio{padding:24px;color:var(--mute)}
</style></head><body>
<header>
<h1>Estadísticas NBA</h1>
<div class="sub" id="sub"></div>
<nav role="tablist">
<button role="tab" data-t="lideres" aria-selected="true">Líderes por equipo</button>
<button role="tab" data-t="equipos" aria-selected="false">Equipos</button>
<button role="tab" data-t="jugadores" aria-selected="false">Jugadores</button>
</nav></header>
<main id="main"></main>
<script>
const D=__DATA__;
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let tab="lideres",team=D.teams.length?D.teams[0].abbr:"",q="";
const sort={equipos:["pts",true],jugadores:["pts",true]};
$("#sub").textContent=`Temporada ${D.temporada} · últimos ${D.n} juegos · actualizado ${D.actualizado}`;

function tabla(id,rows,cols){
  const [k,d]=sort[id];
  rows=[...rows].sort((a,b)=>{const x=a[k],y=b[k];return (typeof x==="string"?x.localeCompare(y):x-y)*(d?-1:1)});
  const th=cols.map(c=>`<th tabindex="0" data-k="${c[0]}" ${c[0]===k?"data-on":""}>${c[1]}${c[0]===k?(d?" ▼":" ▲"):""}</th>`).join("");
  const tr=rows.map(r=>"<tr>"+cols.map(c=>`<td class="${c[2]?"":"n"}">${esc(c[3]?c[3](r):r[c[0]])}</td>`).join("")+"</tr>").join("");
  return `<div class="wrap"><table><thead><tr>${th}</tr></thead><tbody>${tr||""}</tbody></table>${rows.length?"":'<div class="vacio">Sin resultados.</div>'}</div>`;
}
function bind(id){
  document.querySelectorAll("th[data-k]").forEach(h=>{
    const go=()=>{const k=h.dataset.k,s=sort[id];sort[id]=[k,s[0]===k?!s[1]:true];render()};
    h.onclick=go;h.onkeydown=e=>{if(e.key==="Enter")go()};
  });
}
function lideres(){
  const t=D.teams.find(x=>x.abbr===team);
  const ps=D.players.filter(p=>p.team===team&&p.gp>=3);
  const top=(k,l)=>`<div class="card"><h3>${l}</h3>`+[...ps].sort((a,b)=>b[k]-a[k]).slice(0,5).map((p,i)=>`<div class="row ${i?"":"top"}"><span>${esc(p.name)}</span><b>${p[k]}</b></div>`).join("")+(ps.length?"":'<div class="vacio">Sin datos.</div>')+`</div>`;
  const opts=D.teams.map(x=>`<option value="${esc(x.abbr)}" ${x.abbr===team?"selected":""}>${esc(x.name)}</option>`).join("");
  return `<div class="bar"><label>Equipo <select id="sel">${opts}</select></label></div>
  <div class="card"><div class="sum"><div><span>Récord (últimos ${D.n})</span><b>${t.w}-${t.l}</b></div><div><span>Puntos por partido</span><b>${t.pts}</b></div><div><span>Puntos en contra</span><b>${t.opp}</b></div></div></div>
  <div class="grid">${top("pts","Más puntos por partido")}${top("reb","Más rebotes por partido")}${top("ast","Más asistencias por partido")}</div>
  <p class="sub">Se muestran jugadores con al menos 3 juegos dentro de los últimos ${D.n} del equipo.</p>`;
}
function render(){
  document.querySelectorAll("nav button").forEach(b=>b.setAttribute("aria-selected",b.dataset.t===tab));
  const m=$("#main");
  if(!D.teams.length){m.innerHTML='<div class="vacio">No hay datos todavía.</div>';return}
  if(tab==="lideres"){m.innerHTML=lideres();$("#sel").onchange=e=>{team=e.target.value;render()}}
  else if(tab==="equipos"){
    m.innerHTML=tabla("equipos",D.teams,[["name","Equipo",1],["w","G",0,r=>r.w],["l","P",0,r=>r.l],["pts","PTS a favor"],["opp","PTS en contra"],["last","Último juego"]]);bind("equipos")}
  else{
    m.innerHTML=`<div class="bar"><input id="q" type="search" placeholder="Buscar jugador o equipo" value="${esc(q)}"></div><div id="t"></div>`;
    const draw=()=>{const f=D.players.filter(p=>(p.name+" "+p.team).toLowerCase().includes(q.toLowerCase()));
      $("#t").innerHTML=tabla("jugadores",f,[["name","Jugador",1],["team","Equipo",1],["gp","PJ"],["pts","PTS"],["reb","REB"],["ast","AST"],["min","MIN"],["last","Último"]]);bind2()};
    const bind2=()=>document.querySelectorAll("th[data-k]").forEach(h=>{const go=()=>{const k=h.dataset.k,s=sort.jugadores;sort.jugadores=[k,s[0]===k?!s[1]:true];draw()};h.onclick=go;h.onkeydown=e=>{if(e.key==="Enter")go()}});
    $("#q").oninput=e=>{q=e.target.value;draw();};draw();
  }
}
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{tab=b.dataset.t;render()});
render();
</script></body></html>
"""

if __name__ == "__main__":
    main()
