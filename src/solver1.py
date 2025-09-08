from typing import List, Dict, Tuple, Set
from my_request import MyRequest

import sys
from collections import defaultdict
import json
import random


if __name__ == '__main__':
    my_req = MyRequest()
    res = my_req.select("quintus")
    print(f'[Response /select]: {res}')
    
    room_count: int = 30     # 部屋数
    sample_count: int = 1   # ランダムウォークを行う回数
    first_plans: List[List[int]] = []
    
    random.seed(42)
    for _ in range(sample_count):
        plan = []
        for i in range(room_count * 18):
            plan.append(random.randint(0, 5))
        first_plans.append(plan)
    
    print(f'First Plans: {first_plans}')
    res = my_req.explore(first_plans)
    print(f'[Response /explore] {res.status_code} {res.text}')
    
    data = json.loads(res.text)
    first_walks: List[List[int]] = data['results']
    print(f'walks: {first_walks}')
    print('-' * 50)
    
    group_count: int = min(room_count, 4)                           # グループ数
    gd2gs: Dict[Tuple[int, int], Set[int]] = defaultdict(set)       # (group, door) -> group set
    g2rcnt: List[int] = [0 for _ in range(group_count)]             # グループの部屋数（推定）
    g2detect_rcnt: List[bool] = [False for _ in range(group_count)] # 部屋数を特定できたか
    
    for plan, walk in zip(first_plans, first_walks):
        for i in range(len(plan)):
            gd2gs[(walk[i], plan[i])].add(walk[i + 1])
    gd2gs = {key: gd2gs[key] for key in sorted(gd2gs)} # (グループ番号, ドア番号)昇順にキーをソートする
    
    for key, val in gd2gs.items():
        print(f'group: {key[0]}, door: {key[1]} -> groups: {val}')
        g2rcnt[key[0]] = max(g2rcnt[key[0]], len(val))
    
    sum_rcnt = 0
    for rcnt in g2rcnt:
        sum_rcnt += rcnt
    print(f'sum_rcnt: {sum_rcnt}')
    max_room_count: int = (room_count + group_count - 1) // group_count
    print(f'max_room_count: {max_room_count}')
    
    if sum_rcnt == room_count:
        print('All Group size were detected')
        for i in range(group_count):
            print(f'  - group{i}.roomCount: {g2rcnt[i]}')
            g2detect_rcnt[i] = True
    else:
        print('Some Group size may be detected')
        for i in range(group_count):
            if g2rcnt[i] == max_room_count:
                g2detect_rcnt[i] = True
                print(f'  - detect: group{i}.roomCount: {g2rcnt[i]}')
            else:
                g2detect_rcnt[i] = False
                print(f'  - not detect: group{i}.roomCount: {g2rcnt[i]}')
    
    # 部屋の識別 (これは完全な方法ではないが、ドア0～5の行き先グループ番号 (4^6通り) のダブりがないと仮定して推定する。)
    # リクエストは異なるグループ番号のものはバッチで投げやすい。同じグループ番号のものは、部屋数分溜まったら枝刈りしたいので1個ずつ投げる。
    g2prefix_plans: List[List[List[int]]] = [[] for _ in range(group_count)] # g2prefix_plans[group_id]: [plan0, plan1, ...]
    g2plans_set: List[Set[Tuple[int]]] = [set() for _ in range(group_count)] # 明らかなプランの重複を弾くため (setにlistは入れられないので、移動計画をtupleにする)
    for plan, walk in zip(first_plans, first_walks):
        prefix_plan = []
        for i in range(len(plan) + 1 - 2): # plan[0, i)を実行したらグループlast_g = walk[i]にいる。これが同じになるプラン同士を区別したい。
                                       # 最大で+2だけ長さを増やすので、それを加味して、制限長-2を心掛けたい
            last_group = walk[i]
            if tuple(prefix_plan) not in g2plans_set[last_group]:
                g2prefix_plans[last_group].append(prefix_plan.copy())
                g2plans_set[last_group].add(tuple(prefix_plan))
            if i < len(plan):
                prefix_plan.append(plan[i])
    
    g2room_dict: List[Dict[Tuple[int], List[int]]] = [{} for _ in range(group_count)] # g2room_dict[group_id]: {(g0, ..., g5): plan} (g0～g5: ドア0～5の行き先グループ番号, plan: 命令列)
    g2finish_req1: List[bool] = [False for _ in range(group_count)]
    
    i = 0
    while True:
        sum_rcnt = 0 # 合計部屋数をリセット
        for g in range(group_count):
            sum_rcnt += len(g2room_dict[g])
        
        for g in range(group_count):
            if i >= len(g2prefix_plans[g]):
                g2finish_req1[g] = True
            elif sum_rcnt == room_count:
                g2finish_req1[g] = True
            elif len(g2room_dict[g]) >= max_room_count:
                g2finish_req1[g] = True
            elif len(g2room_dict[g]) == g2rcnt[g] and g2detect_rcnt[g]:
                g2finish_req1[g] = True
        
        plans: List[List[int]] = []
        for g in range(group_count):
            if g2finish_req1[g] == False:
                prefix_plan = g2prefix_plans[g][i]
                # 部屋特定のため、ドア0～6をつける
                for door in range(6):
                    plan = prefix_plan + [door]
                    plans.append(plan)
        
        if len(plans) == 0:
            break
        
        # リクエストを投げる
        my_req = MyRequest()
        res = my_req.explore(plans)
        queryCount = json.loads(res.text)['queryCount']
        print(f'- Request plans length: {len(plans)}, i: {i}')
        print(f'- Response {res.status_code}, queryCount: {queryCount}')
        
        walks: List[List[int]] = json.loads(res.text)['results']
        for j in range(len(plans) // 6):
            next_groups: List[int] = []
            for door in range(6):
                next_group = walks[6 * j + door][-1] # 最後の観測が行き先のグループ番号
                next_groups.append(next_group)
            plan: List[int] = plans[6 * j][:-1] # 最後のドアの分を削る
            group: int = walks[6 * j][-2]       # リストの末尾の1つ前がplanに相当するグループなはず
            
            if tuple(next_groups) not in g2room_dict[group]:
                g2room_dict[group][tuple(next_groups)] = plan
                print(f'- Register g2room_dict[{group}][{next_groups}] = {plan}')
            
        i += 1
    
    print('-' * 50)
    for g in range(group_count):
        for (doors, plan) in g2room_dict[g].items():
            print(f'group: {g}, door_to_next_group: {doors}, plan: {plan}')

    # 部屋を区別できたので、各部屋に番号を振り、(部屋番号, ドア番号) に対して、行き先の部屋番号を特定していきます。
    # n=3,6のケースでは、グループ番号から一意に部屋番号を特定できるのに、無駄にリクエストを投げる実装になっているんですが、
    # とりあえず正のスコアを取りたいので、今はナイーブに36n回のリクエストを投げます。
    plans = []
    r2dtng: List[Tuple[int]] = []                               # room番号 -> door_to_next_group
    g2rooms: List[List[int]] = [[] for _ in range(group_count)] # group番号 -> room番号のリスト
    for g in range(group_count):
        for (door_to_next_group, plan) in g2room_dict[g].items(): # このループの内部にはroom_count回入ります。
            g2rooms[g].append(len(r2dtng))
            r2dtng.append(door_to_next_group)
            for door in range(6):
                for next_door in range(6):
                    plans.append(plan + [door, next_door])
    
    r2group: List[int] = [-1 for _ in range(room_count)] # room -> group
    for g in range(len(g2rooms)):
        for room in g2rooms[g]:
            r2group[room] = g

    print()
    print(f'len(plans): {len(plans)}')
    res = my_req.explore(plans)
    queryCount = json.loads(res.text)['queryCount']
    walks = json.loads(res.text)['results']
    print(f'Response {res.status_code}, len(walks): {len(walks)}, queryCount: {queryCount}')
    
    room_id: int = 0
    rd2room: List[List[int]] = [[-1 for door in range(6)] for room in range(room_count)] # [room][door]: next_room
    
    for g in range(group_count):
        for (door_to_next_group, plan) in g2room_dict[g].items():
            for door in range(6):
                last_groups = []
                for next_door in range(6):
                    last_group = walks[room_id * 36 + door * 6 + next_door][-1]
                    last_groups.append(last_group)
                
                # g.doorの行き先グループ番号
                next_g = door_to_next_group[door]
                is_find = False
                for next_r in g2rooms[next_g]:
                    if r2dtng[next_r] == tuple(last_groups):
                        rd2room[room_id][door] = next_r
                        is_find = True
                        break
                if is_find == False:
                    print('[Error] 行き先の部屋の特定に失敗しました。')
                    sys.exit(1)
            # インクリメントを忘れずに
            room_id += 1
    
    print('-' * 50)
    for room in range(room_count):
        print(f'room: {room} -> door_to_next_rooms: {rd2room[room]}')
    
    # 回答を作れるかどうかのチェック
    for r1 in range(room_count):
        for r2 in range(r1 + 1, room_count):
            count_1_to_2 = 0
            count_2_to_1 = 0
            for door in range(6):
                if rd2room[r1][door] == r2:
                    count_1_to_2 += 1
                if rd2room[r2][door] == r1:
                    count_2_to_1 += 1
            if count_1_to_2 != count_2_to_1:
                print(f'[Error] 行き先の個数が合わないようです。r1: {r1}, r2: {r2}')
                sys.exit(1)
    
    print()
    print('接続関係を作成します...')
    
    connections: List[Dict] = []
    for r1 in range(room_count):
        for r2 in range(r1 + 1, room_count):
            doors1 = []
            doors2 = []
            for door in range(6):
                if rd2room[r1][door] == r2:
                    doors1.append(door)
                if rd2room[r2][door] == r1:
                    doors2.append(door)
            
            for (door1, door2) in zip(doors1, doors2):
                data = {
                    "from": {"room": r1, "door": door1},
                    "to": {"room": r2, "door": door2}
                }
                connections.append(data)
    
    # self loopを忘れずに
    for room in range(room_count):
        for door in range(6):
            if rd2room[room][door] == room:
                data = {
                    "from": {"room": room, "door": door},
                    "to": {"room": room, "door": door}
                }
                connections.append(data)
    
    print('-' * 50)
    print(f'rooms: {r2group}')
    print(f'startingRoom: {0}') # 決め打ちでいいかは不明
    print(f'connections: {connections}')
    print()
    print('guess!')
    res = my_req.guess(r2group, 0, connections)
    print(f'/guess Response: {res.status_code}, {res.text}')