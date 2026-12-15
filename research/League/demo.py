"""Build two independent practice seasons without touching the live league."""
import json
from pathlib import Path
from entries import ROOT, frozen, import_card
import season
import board


def play_demo(base):
    base.mkdir(exist_ok=False,parents=True)
    cards=[]
    for idx,(title,bid,t,only) in enumerate([
        ('只叫 4 个 1',19,.5,True),('谨慎开骰',None,.4,False),('先叫 3 个 5',17,.67,False)
    ]):
        data=dict(schema='dicelab.card.1',name=title,version=1,
                  card=dict(bid=bid,threshold=t,only=only),frozen=True)
        path=base/f'card-{idx+1}.json'
        season.dump(path,data)
        cards.append(import_card(path,base))
    for key,prior,roster in [('demo-01',None,cards[:2]),
                             ('demo-02','demo-01',[frozen('switch-study'),cards[2]])]:
        folder=base/key
        season.make_plan(folder,roster,100,prior,True)
        result=season.run(folder)
        season.verify(folder,True)
        board.render(folder,result)
        print(key,'复核与逐局重放通过。',[(r.get('cardName',r['project']),r['wins'],r['games']) for r in result['rows']])


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    play_demo(args.folder.resolve())

