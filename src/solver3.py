from typing import List, Dict, Tuple, Set
from my_request import MyRequest

import sys
from collections import defaultdict
import json
import random

class UnionFind:
    def __init__(self, n):
        self.n = n
        self.par = [i for i in range(n)]
    
    def root(self, x):
        if self.par[x] == x:
            return x
        self.par[x] = self.root(self.par[x])
        return self.par[x]
    
    def same(self, x, y):
        return self.root(x) == self.root(y)
    
    def merge(self, x, y):
        x = self.root(x)
        y = self.root(y)
        if x == y:
            return
        self.par[x] = y

    def groups(self) -> List[List[int]]:
        root2vs: Dict[int, List[int]] = defaultdict(list)
        for v in range(self.n):
            r = self.root(v)
            root2vs[r].append(v)
        return list(root2vs.values())


if __name__ == '__main__':
    my_req = MyRequest(sleep_time_sec=0.0)
    my_req.select("iod")
    
    room_count: int = 90
    first_plan: List[int] = []
    
    random.seed(42)
    for _ in range(room_count * 6):
        first_plan.append(random.randint(0, 5))
    
    print(f'First Plan: {first_plan}')
    res = my_req.explore([first_plan])
    print(f'[Response /explore] {res.status_code} {res.text}')
    first_walk: List[int] = json.loads(res.text)['results'][0]
    
    # i2g[i]: plan[0, i)実行後にいる部屋のラベル (groupの頭文字でg)
    i2g: List[int] = [-1 for i in range(room_count * 6 - 1)]
    # i2n[i][j]: plan[0, i)実行後のドアjの行き先グループ (nextの頭文字でn)
    i2n: List[List[int]] = [[-1 for j in range(6)] for i in range(room_count * 6 - 1)]
    # gn2is[g, n] => [i_1, ..., i_k]
    # 部屋ラベルがgで、ドアの行き先リストがn になるような、first_plan[0:i_1], ..., first_plan[0:i_k]を管理
    gn2is: Dict[Tuple[int, Tuple[int]], List[int]] = defaultdict(list)
    
    plans: List[List[int]] = []
    for i in range(room_count * 6 - 1):
        for j in range(6):
            plans.append(first_plan[0:i] + [j])
    
    res = my_req.explore(plans)
    queryCount = json.loads(res.text)['queryCount']
    print(f'Response /explore {res.status_code}, queryCount: {queryCount}')
    walks = json.loads(res.text)['results']
    for i in range(room_count * 6 - 1):
        i2g[i] = walks[6 * i][-2]
        for j in range(6):
            i2n[i][j] = walks[6 * i + j][-1]
        gn2is[(i2g[i], tuple(i2n[i]))].append(i)
    print(f'len(gn2is): {len(gn2is)}')
    
    # 部屋の識別。リクエスト回数が超多いですが、効率は妥協します。
    plans: List[List[int]] = []
    for (gn, ids) in gn2is.items():
        g, nexts = gn
        y = (g + 1) % 4 # relabel
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                plan = first_plan[0:ids[i]] + [y + 6] + first_plan[ids[i]:ids[j]]
                plans.append(plan)
    
    res = my_req.explore(plans)
    queryCount = json.loads(res.text)['queryCount']
    print(f'Response /explore {res.status_code}, queryCount: {queryCount}')
    walks = json.loads(res.text)['results']
    
    cor: int = 0
    # (i, group, nexts, state): plan[i]に対応する部屋, 初期ラベルはgroup, ドアの行き先グループ列はnexts, 木炭による区別状態はstate (0,1あるいは0,1,2)
    # i昇順にソートしておくこと。
    rooms: List[Tuple[int, int, Tuple[int], int]] = []
    for (gn, ids) in gn2is.items():
        g, nexts = gn
        y = (g + 1) % 4
        uf = UnionFind(len(ids)) # 木炭なしでは区別できない移動計画の個数
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                assert walks[cor][-1] in (g, y), f"gn: {gn}, ids: {ids}, i: {i}, j: {j}, walks[{cor}][-1]: {walks[cor][-1]}, g: {g}, y: {y}"
                if walks[cor][-1] == y: # ids[i]と同じ部屋
                    uf.merge(i, j)
                cor += 1
        
        gs = uf.groups()
        cnt = room_count // len(gn2is)
        assert len(gs) == cnt
        for i in range(len(gs)):
            rooms.append((ids[gs[i][0]], g, nexts, i))  
    rooms.sort()
    
    for i, room in enumerate(rooms):
        print(f'Room {i}: {room}')
    assert len(rooms) == room_count, f"部屋の特定に失敗しました"
    
    # i <= jについて、「部屋jのドアxxの行き先は部屋i」という情報を得る
    plans: List[List[int]] = []
    for i in range(room_count):
        for j in range(i, room_count):
            xi, gi = rooms[i][0], rooms[i][1]
            xj = rooms[j][0]
            y = (gi + 1) % 4
            for k in range(6):
                plan = first_plan[0:xi] + [y + 6] + first_plan[xi:xj] + [k]
                plans.append(plan)
    
    # Internal Server Errorの対策として、大きすぎるリクエストは分割して送る。
    walks: List[List[int]] = []
    BATCH_SIZE = 5000
    for i in range((len(plans) + BATCH_SIZE - 1) // BATCH_SIZE):
        plan_batch = plans[i * BATCH_SIZE:(i + 1) * BATCH_SIZE]
        res = my_req.explore(plan_batch)
        queryCount = json.loads(res.text)['queryCount']
        print(f'Response /explore batch_{i} {res.status_code}, queryCount: {queryCount}')
        walks_batch = json.loads(res.text)['results']
        walks.extend(walks_batch)
    
    print(f"len(plans): {len(plans)}, len(walks): {len(walks)}")
    
    # [room][door]: next_room
    rd2room: List[List[int]] = [[-1 for door in range(6)] for room in range(room_count)]
    # (j, door, i) : 部屋jからドアdoorを使って部屋iに移動できる（j > i)。
    rdrs: List[Tuple[int, int, int]] = []
    
    cor = 0
    for i in range(room_count):
        for j in range(i, room_count):
            xi, gi = rooms[i][0], rooms[i][1]
            xj, nexts_j = rooms[j][0], rooms[j][2]
            y = (gi + 1) % 4 # 一応チェック用に作る
            for k in range(6):
                next = walks[cor][-1]
                if next != nexts_j[k]:
                    assert nexts_j[k] == gi and next == y, f'i: {i}, j: {j}, k: {k}, cor: {cor}, next: {next}, nexts_j[{k}]: {nexts_j[k]}, gi: {gi}, y: {y}'
                    rd2room[j][k] = i
                    # 逆辺を求めるためのリクエストを作成する
                    if i < j:
                        rdrs.append((j, k, i))
                cor += 1
    print(f'len(rdrs): {len(rdrs)}')
    
    # 次に逆辺のほうを求める
    plans: List[List[int]] = []
    for (j, door, i) in rdrs:
        xi = rooms[i][0]
        xj, gj = rooms[j][0], rooms[j][1]
        y = (gj + 1) % 4
        for k in range(6):
            plan = first_plan[0:xj] + [y + 6, door] + [k]
            plans.append(plan)
    
    res = my_req.explore(plans)
    queryCount = json.loads(res.text)['queryCount']
    print(f'Response /explore {res.status_code}, queryCount: {queryCount}')
    walks = json.loads(res.text)['results']
    
    for iter, (j, door, i) in enumerate(rdrs):
        xi, nexts_i = rooms[i][0], rooms[i][2]
        xj, gj = rooms[j][0], rooms[j][1]
        y = (gj + 1) % 4
        for k in range(6):
            next = walks[6 * iter + k][-1]
            if next != nexts_i[k]:
                assert nexts_i[k] == gj and next == y
                rd2room[i][k] = j
    
    # (部屋, ドア) -> 部屋が確定する
    print('-' * 50)
    for i in range(room_count):
        for k in range(6):
            print(f'room {i}, door {k} -> room: {rd2room[i][k]}')
    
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
    
    # r2group (room -> group)を作成する
    r2group: List[int] = []
    for i, room in enumerate(rooms):
        r2group.append(rooms[i][1])
    
    print('-' * 50)
    print(f'rooms: {r2group}')
    print(f'startingRoom: {0}') # 決め打ちでいいかは不明
    print(f'connections: {connections}')
    print()
    print('guess!')
    res = my_req.guess(r2group, 0, connections)
    print(f'/guess Response: {res.status_code}, {res.text}')