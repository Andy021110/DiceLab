"""Bundle the two finished practice-season summaries. No judge or private state."""
import json
from pathlib import Path
base=Path(__file__).resolve().parents[1]
def build():
    rows=[]
    for season in ('demo-01','demo-02'):
        d=json.loads((base/'research/League/demo'/season/'standings.json').read_text())
        if d.get('schema')!='dicelab.league.1' or not d['demo'] or not d['verified'] or d['season']!=season:
            raise ValueError(season)
        rows.append(d)
    text=json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    (base/'web/league-data.js').write_text('window.LeagueDemos='+text+';\n')
if __name__=='__main__':build()
