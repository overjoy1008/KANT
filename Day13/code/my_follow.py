import numpy as np
from sim import Sim

s = Sim('follow')
s.spawn('robot', 1.5, 9.5)

def step(t):
    arrow = s.pos('turtle1') - s.pos('robot')
    dist = np.linalg.norm(arrow)
    way = arrow / dist
    s.go('robot', way, 1.2)
    s.say(f'남은 거리 {dist:.2f}')
    return dist < 0.5

s.run(step)