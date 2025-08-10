from sleeper_wrapper import League
from collections import Counter
from itertools import repeat
import requests
import json
from concurrent.futures import ThreadPoolExecutor

year = 2024 
week = 1
leagueids = {2024: 1049718245261012992, 2025: 1180354171184619520}

filename = "players.json"
try:
    with open(filename, 'r') as f:
        players = json.load(f)

except:
    #get all players. sleeper does not let you grab just one player_id at a time. instead just save json. update at the end of the season with new players
    url = "https://api.sleeper.app/v1/players/nfl"
    response = requests.get(url)
    players = json.loads(response.text)
    with open(filename, 'w') as f:
        json.dump(players, f)

###
league = League(leagueids[year])
rosters = league.get_rosters()
users = league.get_users()
user_mapping = {u['user_id']: u['display_name'] for u in users}
roster_mapping = {r['roster_id']: user_mapping[r['owner_id']] for r in rosters}

def weekly_lineup(d): #get player:user assoc
    output = {}
    for k, v in d.items():
        for i in v:
            output[i] = k 
    return output

#get weekly starting lineups
matchups = league.get_matchups(week)
lineups = {i['roster_id']:i['starters'] for i in matchups}
lineups = weekly_lineup(lineups)

#helpers
def list2dict(l): 
    d = {}
    for j in l:
        d.update(j)
    return d

def get_max(d): #get player and max value from list of dict (i.e. [{player1:value},{player2:value}, etc.])
    counter = Counter()
    for i in d:
        counter.update(i)
    return counter.most_common(1)[0]

def player_helper(args): #pass multiple params to action 
    return action(*args)

def player_points():
    return [{k:v} for i in matchups for k, v in zip(i['starters'],i['starters_points']) if k != '0' and players[k]['position'] != 'DEF']

#get proj by player
def action(player_id, pull_type, week):
    # pull_type = 'stats'
    url = f'https://api.sleeper.com/{pull_type}/nfl/player/{player_id}?season_type=regular&season={year}&week={week}'
    response = requests.get(url)
    if response.status_code == 200:
        player_result = json.loads(response.text)
        if player_result is None:
            return [{player_id:0}]
        elif week == 1:
            return [{player_id:player_result.get('stats').get('rec') if player_result.get('stats').get('rec') is not None else 0}]
        elif week == 2:
            return [{player_id:player_result.get('stats').get('pts_ppr') if player_result.get('stats').get('pts_ppr') is not None else 0}]
        elif week == 4:
            return [{player_id:player_result.get('stats').get('pass_rush_yd') if player_result.get('stats').get('pass_rush_yd') is not None else 0}]
        elif week == 6:
            return [{player_id:player_result.get('stats').get('rec_yd') if player_result.get('stats').get('rec_yd') is not None else 0}] #rec_air_yd if just ball in the air
        elif week == 8:
            return [{player_id:player_result.get('stats').get('rec_td_lng') if player_result.get('stats').get('rec_td_lng') is not None else 0}] #include rush_td_lng, pass_td_lng??


#lazy...get each week
result = []
if week in [2,3,5,10]:
    player_points = player_points()

if week in [1,4,6,8]:
    pool = ThreadPoolExecutor(max_workers = 10)
    stats = [y for x in pool.map(player_helper, zip(lineups.keys(), repeat('stats'), repeat(week))) for y in x]

def get_player_stats(s):
    for p in s: 
        if {k:v for k,v in p.items()} != {}:
            result.append(p)

if week in [1,6,8,10]:
    get_player_stats(stats)

if week == 2:
    pool = ThreadPoolExecutor(max_workers = 10)
    projections = [y for x in pool.map(player_helper, zip(lineups.keys(), repeat('projections'), repeat(week))) for y in x]
    points = list2dict(player_points)
    proj = list2dict(projections)
    result = [{k: points.get(k,0) - proj.get(k,0)} for k in set(points.keys()) | set(proj.keys())]

if week == 3:
    for p in player_points: 
        if {k:v for k,v in p.items() if players[k].get('years_exp') == 1} != {}:
            result.append(p) 

if week == 4: #uses passing & rushing. would not include rare rec or special teams yards...
    for p in stats: 
        if {k:v for k,v in p.items() if players[k]['position'] == 'QB'} != {}:
            result.append(p)

if week == 5:
    for p in player_points: 
        if {k:v for k,v in p.items() if players[k].get('age') >=30} != {}:
            result.append(p)

if week == 7: 
    player_points = [{k:v} for i in matchups for k, v in zip(i['starters'],i['starters_points']) if k != '0']
    for p in player_points:
        if {k:v for k,v in p.items() if v <=21} != {}:
            result.append(p)

if week == 9:
    player_points = [{k:v} for i in matchups for k, v in zip(i['starters'],i['starters_points']) if k != '0' and players[k]['position'] == 'DEF']
    get_player_stats(player_points)    

player = get_max(result)
print(roster_mapping[lineups[player[0]]] + ": " + players[player[0]]['first_name'] + " " + players[player[0]]['last_name'] + " - " + str(player[1]))
