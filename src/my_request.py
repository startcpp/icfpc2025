from typing import List, Dict
import requests
import time

class MyRequest:
    def __init__(self, sleep_time_sec: float = 0.1):
        with open('id.txt', 'r') as f:
            self.id = f.readline()
        self.url = "https://31pwr5t6ij.execute-api.eu-west-2.amazonaws.com"
        self.sleep_time_sec = sleep_time_sec
    
    # query: "select", "explore", "guess" のいずれか
    def request(self, query: str, json_data: Dict) -> requests.Response:
        if self.sleep_time_sec > 0:
            time.sleep(self.sleep_time_sec)
        return requests.post(f"{self.url}/{query}", json=json_data) 

        
    def select(self, problemName: str) -> requests.Response:
        data = {
            "id": self.id,
            "problemName": problemName
        }
        return self.request("select", data)


    # ドア移動 (0～5）、ラベル変更 (6,7,8,9)
    def explore(self, plans: List[List[int]]) -> requests.Response:
        data = {
            "id": self.id,
            "plans": [self.convert_plan_to_str(plan) for plan in plans]
        }
        return self.request("explore", data)

    
    def guess(self, rooms: List[int], startingRoom: int, connections: List[Dict]) -> requests.Response:
        data = {
            "id": self.id,
            "map": {
                "rooms": rooms,
                "startingRoom": startingRoom,
                "connections": connections
            }
        }
        return self.request("guess", data)

    
    def convert_plan_to_str(self, plan: List[int]) -> str:
        s = ''
        for p in plan:
            if p >= 6: # relabel: plan - 6
                s += '[' + str(p - 6) + ']'
            else:
                s += str(p)
        return s