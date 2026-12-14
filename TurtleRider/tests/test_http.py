import json
import re
import threading
import urllib.error
import urllib.request

import pytest

from app import make_server
from engine import Engine


@pytest.fixture
def server(tmp_path):
    engine=Engine(True,tmp_path);server=make_server(engine,0)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    url=f'http://127.0.0.1:{server.server_port}'
    token=re.search("TURTLERIDER_TOKEN='([^']+)'",urllib.request.urlopen(url).read().decode())[1]
    yield url,token,engine
    engine.close();server.shutdown();server.server_close();thread.join(timeout=2)


def request(url,data=None,headers=None):
    return urllib.request.urlopen(urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,headers=headers or {}),timeout=3)


def test_remote_host_and_unauthenticated_commands_rejected(server):
    url,token,engine=server
    for path,body,headers in [('/api/state',None,{'Host':'attacker.invalid'}),('/api/stop',{},{}),
        ('/api/stop',{}, {'Origin':'https://attacker.invalid','X-TurtleRider-Token':token})]:
        with pytest.raises(urllib.error.HTTPError) as error:request(url+path,body,headers)
        assert error.value.code==403
    assert engine.phase=='lobby'


def test_authorized_local_request_and_no_static_path_escape(server):
    url,token,engine=server
    assert request(url+'/api/state').status==200
    assert request(url+'/api/demo',{}, {'X-TurtleRider-Token':token}).status==200
    with pytest.raises(urllib.error.HTTPError) as error:request(url+'/../engine.py')
    assert error.value.code==404


def test_map_image_revision_stays_with_its_geometry(server):
    import numpy as np
    from core import Grid
    url,token,engine=server
    with engine.lock:
        engine.set_map(Grid(np.zeros((2,3)),.1,[0,0,0]));original=engine.png
        engine.set_map(Grid(np.zeros((4,6)),.1,[-1,-1,0]))
    assert request(url+'/api/map.png?r=1').read()==original
    current=json.loads(request(url+'/api/state').read())
    assert current['map']['width']==6 and current['map']['revision']==2


def test_quit_without_save_uses_discard_and_rejects_ambiguous_values(server):
    import time
    url,token,engine=server;headers={'X-TurtleRider-Token':token}
    with pytest.raises(urllib.error.HTTPError) as error:request(url+'/api/quit',{'save':'false'},headers)
    assert error.value.code==400 and not engine.closing.is_set()
    request(url+'/api/play',{'client':'test'},headers)
    until=time.monotonic()+3
    while engine.phase!='playing' and time.monotonic()<until:time.sleep(.03)
    with engine.lock:engine.persist()
    draft=engine.folder
    assert request(url+'/api/quit',{'save':False},headers).status==200
    assert engine.closed.wait(3) and not draft.exists()
    assert not (engine.sessions_root/draft.name).exists()
