import numpy as np
from sim import Sim, heading, unit

s = Sim('guard')
s.put('turtle1', 3, 3)
s.spawn('guard', 5.5, 5.5)

def step(t):
    look = heading(s.theta('guard'))
    d = s.pos('turtle1') - s.pos('guard')
    dot = look @ unit(d)
    seen = dot > 0.5 and np.linalg.norm(d) < 4
    s.drive('guard', 0, 0 if seen else 0.5)
    s.say(f'내적 {dot:.2f} ' + ('시야 안' if seen else '시야 밖'))

s.run(step)