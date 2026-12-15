'use strict';
const $=id=>document.getElementById(id), client=crypto.randomUUID(), keys=new Set();
let state=null,sequence=0,owned=false,modal=null,toastTimer,first=true,selectedMode=null,mapImage=null,mapMeta=null,mapRevision=-1,mapLoading=-1,markerHash='',trail=[],lastPose=null,postBusy=false,quitting=false,sessionPending=false,powerAction=null;
const token=window.TURTLERIDER_TOKEN;
async function api(path,data={},timeout=5000){const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);try{const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-TurtleRider-Token':token},body:JSON.stringify(data),signal:controller.signal});const result=await r.json();if(!r.ok)throw new Error(result.error||'요청 실패');return result;}finally{clearTimeout(timer);}}
function toast(message,error=false){$('toast').textContent=message;$('toast').classList.toggle('error',error);$('toast').classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.remove('show'),3600);}
function act(fn){Promise.resolve().then(fn).catch(e=>toast(e.message,true));}
function clearKeys(){keys.clear();highlight();}
function highlight(){for(const k of ['w','s','a','d'])$('key-'+k).classList.toggle('active',keys.has(k));}
function show(id,yes){$(id).classList.toggle('hidden',!yes);}
function stop(pause=true,reason='정지'){clearKeys();return api('stop',{pause,reason,hard:reason.startsWith('R')});}
function pause(){if(!(['playing','starting'].includes(state?.phase)||state?.phase==='error'&&state.session)||modal==='marker'||quitting||sessionPending)return;clearKeys();modal='pause';show('pause-modal',true);act(()=>stop(true,'ESC · 일시정지'));}
function openMarker(){if(!state?.pose||state.phase!=='playing')return toast('위치를 먼저 확인하세요.');modal='marker';clearKeys();act(()=>stop(true,'마커 위치 기록'));const p=state.pose;$('marker-x').value=p.x.toFixed(3);$('marker-y').value=p.y.toFixed(3);$('marker-yaw').value=Math.round(p.yaw*180/Math.PI);$('marker-name').value='';show('marker-modal',true);setTimeout(()=>$('marker-name').focus(),30);}
function closeMarker(){show('marker-modal',false);modal=null;}
async function resume(){if(quitting)return;clearKeys();if(state?.phase==='playing'){await api('resume',{client});owned=true;state.mode='manual';}modal=null;show('pause-modal',false);}
async function selectProfile(profile){if(!state||state.manual_profile===profile)return;await api('manual-profile',{profile,client,sequence:++sequence});state.manual_profile=profile;toast((profile==='bold'?'과감':'안전')+' 모드');}
for(const profile of ['safe','bold'])$('profile-'+profile).onclick=()=>act(()=>selectProfile(profile));
function takeOver(){return api('takeover',{client,keys:[...keys],sequence:++sequence,sent_at:Date.now()/1000});}
$('manipulator-on').onclick=()=>act(async()=>{clearKeys();await api('manipulator',{client,enabled:true});});
$('manipulator-off').onclick=()=>act(async()=>{if(!state?.manipulator?.available)return;clearKeys();await api('manipulator',{client,enabled:false,supported:true});});
function updateManipulator(){const m=state.manipulator||{};show('manipulator-hud',!!m.present||state.kind==='demo');const enabled=state.phase==='playing'&&owned&&m.available&&!m.busy;$('manipulator-on').disabled=!enabled||m.phase==='on';$('manipulator-off').disabled=!enabled||m.phase==='off';$('manipulator-on').setAttribute('aria-pressed',String(m.phase==='on'));$('manipulator-off').setAttribute('aria-pressed',String(m.phase==='off'));$('manipulator-status').textContent=(m.status||'준비 중')+(m.busy?' '+m.progress+'%':'');$('manipulator-status').title=m.error||'';$('manipulator-hud').classList.toggle('arm-busy',!!m.busy);if(m.present&&state.kind==='robot')$('radio-install-open').disabled=true;document.querySelector('.radio-hud').classList.toggle('hidden',!!m.present&&state.kind==='robot');updateArmSliders();}
let armSending=false,armPendingId=null,armDragging=null;
function armSliderLabel(axis){const value=Number($('arm-'+axis).value);$('arm-'+axis+'-value').textContent=axis==='gripper'?value+'%':Math.abs(value)<1?'정면':(value>0?'왼쪽 ':'오른쪽 ')+Math.abs(value)+'°';}
function armBaseMoving(){return state.navigation.active||['navigation','canceling','waiting_tf'].includes(state.mode)||Math.abs(state.actual.linear||0)>.005||Math.abs(state.actual.angular||0)>.03||Math.abs(state.command.linear||0)>.005||Math.abs(state.command.angular||0)>.03||keys.size>0;}
function updateArmSliders(){
 const m=state.manipulator||{},present=!!m.present||state.kind==='demo';show('arm-sliders',present);document.querySelector('aside').classList.toggle('with-arm',present);
 if(armPendingId!==null&&((m.move_id===armPendingId&&!m.busy)||m.error||['holding','off'].includes(m.phase)||state.phase!=='playing'))armPendingId=null;
 const moving=armBaseMoving(),waiting=armSending||armPendingId!==null,busy=m.busy||waiting;
 const enabled=state.phase==='playing'&&owned&&m.slider_ready&&!busy&&!moving&&!modal;
 for(const axis of ['gripper','rotation']){const input=$('arm-'+axis);input.disabled=!enabled;if(armDragging!==axis&&!busy&&Number.isFinite(m[axis]))input.value=String(Math.round(m[axis]));armSliderLabel(axis);}
 $('arm-slider-status').textContent=busy?'팔 이동 중 · 잠금':moving?'주행 중 · 잠금':m.error?'자세 유지 · 확인 필요':!m.sliders?(m.available?'제어기 다시 시작 필요':'팔 제어 준비 중'):!m.slider_ready?'On 후 조절':'손을 놓으면 이동';
 $('arm-slider-status').title=m.error||'';
}
for(const axis of ['gripper','rotation']){
 const input=$('arm-'+axis);input.onpointerdown=()=>{armDragging=axis;};input.onpointerup=input.onpointercancel=input.onblur=()=>{armDragging=null;};
 input.oninput=()=>armSliderLabel(axis);
 input.onchange=()=>act(async()=>{
  const value=Number(input.value);armDragging=null;if(armSending||armPendingId!==null)return;
  armSending=true;clearKeys();updateArmSliders();
  try{const result=await api('manipulator/move',{client,axis,value});armPendingId=result.move_id;}
  finally{armSending=false;updateArmSliders();}
 });
}
function radioInstallDialog(){if(state?.manipulator?.present&&state.kind==='robot')return toast('팔 전용 펌웨어에서는 부저 설치를 사용할 수 없습니다.');if(state?.kind==='demo')return toast('데모는 실제 부저를 재생하지 않습니다.');if(!state?.connected)return toast('로봇을 먼저 연결하세요.');clearKeys();act(()=>stop(true,'부저 설치 준비 · 정지'));modal='radio-install';show('pause-modal',false);show('radio-install-modal',true);}
$('radio-play').onclick=()=>act(async()=>{if(!state?.radio?.installed){radioInstallDialog();return;}await api('radio/play',{client});});
$('radio-stop').onclick=()=>act(()=>api('radio/stop'));
$('radio-install-open').onclick=radioInstallDialog;
$('radio-install-cancel').onclick=()=>{show('radio-install-modal',false);modal='pause';show('pause-modal',true);};
$('radio-install-confirm').onclick=()=>act(async()=>{const button=$('radio-install-confirm');button.disabled=true;try{await api('radio/install',{confirmed:true});show('radio-install-modal',false);show('pause-modal',false);modal=null;owned=false;clearKeys();toast('부저 설치 중 · 보드가 재시작됩니다.');}finally{button.disabled=false;}});
function updateRadio(){const r=state.radio||{};const installing=r.installing||state.phase==='installing';$('radio-play').disabled=installing||state.kind==='robot'&&!state.connected||r.installed&&state.phase!=='playing';$('radio-play').setAttribute('aria-pressed',String(!!r.playing));$('radio-stop').disabled=installing||!r.installed;$('radio-install-open').disabled=installing||state.kind!=='robot'||!state.connected;$('radio-install-open').textContent=r.installed?'부저 기능 다시 설치':'부저 기능 설치';$('radio-menu-status').textContent=(r.error||r.status||'준비 필요')+' · 125 BPM · 8분음표 240ms · D4';if(installing)$('connection-message').textContent='부저 설치 중 · 보드 재시작 · 자동 재생 없음';}
$('demo-tab').onclick=()=>act(async()=>{await api('demo');selectedMode='demo';});
$('robot-tab').onclick=()=>{selectedMode='robot';updateLobby();};
let numberTimer;
async function findNumber(){selectedMode='robot';await api('robot-number',{number:$('robot-number').value.trim()});}
$('connect-button').onclick=()=>act(findNumber);
$('robot-number').oninput=()=>{clearTimeout(numberTimer);const value=$('robot-number').value.trim();if(/^\d{1,3}$/.test(value)&&Number(value)>=1&&Number(value)<=202)numberTimer=setTimeout(()=>act(findNumber),500);};
$('robot-number').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();clearTimeout(numberTimer);act(findNumber);}};
$('disconnect-button').onclick=()=>act(()=>api('disconnect'));
$('play-button').onclick=()=>act(async()=>{await api('play',{client});owned=true;sequence=0;trail=[];lastPose=null;mapRevision=-1;mapLoading=-1;mapImage=null;mapMeta=null;clearKeys();});
$('menu-button').onclick=pause;$('continue-button').onclick=()=>act(resume);$('manual-button').onclick=()=>act(async()=>{if(state?.navigation.active)await stop(false,'자율주행 취소 · 수동 운전');else await resume();});
$('add-marker').onclick=openMarker;$('marker-cancel').onclick=closeMarker;
$('marker-form').onsubmit=e=>{e.preventDefault();act(async()=>{await api('markers',{name:$('marker-name').value,x:Number($('marker-x').value),y:Number($('marker-y').value),yaw:Number($('marker-yaw').value)*Math.PI/180});closeMarker();toast('마커 저장 완료');});};
function showLimitValues(){for(const key of ['forward','backward','left','right'])$(key+'-value').textContent=Number($('limit-'+key).value).toFixed(2)+(key==='forward'||key==='backward'?' m/s':' rad/s');}
function openLimits(){clearKeys();modal='limits';show('pause-modal',false);show('limits-modal',true);for(const key of ['forward','backward','left','right'])$('limit-'+key).value=(state?.limits||{forward:.26,backward:.26,left:1.82,right:1.82})[key];showLimitValues();act(()=>stop(true,'속도 설정 · 일시정지'));}
function closeLimits(){show('limits-modal',false);modal='pause';show('pause-modal',true);}
$('limits-button').onclick=openLimits;$('limits-cancel').onclick=closeLimits;
for(const key of ['forward','backward','left','right'])$('limit-'+key).oninput=showLimitValues;
$('limits-max').onclick=()=>{for(const key of ['forward','backward','left','right'])$('limit-'+key).value=(state?.hardware_limits||{forward:.26,backward:.26,left:1.82,right:1.82})[key];showLimitValues();};
$('limits-form').onsubmit=e=>{e.preventDefault();act(async()=>{await api('limits',Object.fromEntries(['forward','backward','left','right'].map(k=>[k,Number($('limit-'+k).value)])));closeLimits();toast('최고 속도 설정 저장');});};
$('save-button').onclick=()=>act(async()=>{await api('save');toast('저장 완료');});
async function quitSession(save){
 if(quitting||sessionPending)return;sessionPending=true;clearKeys();
 const button=$(save?'quit-button':'discard-button'),label=button.textContent;
 for(const el of $('pause-modal').querySelectorAll('button'))el.disabled=true;
 button.textContent='초기 화면으로…';
 try{await api('quit',{save});owned=false;modal=null;show('pause-modal',false);}
 finally{sessionPending=false;button.textContent=label;for(const el of $('pause-modal').querySelectorAll('button'))el.disabled=false;}
}
$('quit-button').onclick=()=>act(()=>quitSession(true));$('discard-button').onclick=()=>act(()=>quitSession(false));
$('exit-button').onclick=()=>act(async()=>{
 if(quitting)return;quitting=true;clearKeys();$('exit-button').disabled=true;
 try{await api('exit');owned=false;$('exit-button').textContent='종료 중…';}
 catch(e){quitting=false;$('exit-button').disabled=false;setTimeout(poll,170);throw e;}
});
function closePower(){show('power-modal',false);modal=null;powerAction=null;}
function openPower(action){
 if(state?.kind!=='robot'||!state.connected||state.power?.busy)return;
 powerAction=action;modal='power';const reboot=action==='reboot';
 $('power-title').textContent=reboot?'로봇 Reboot':'로봇 Shutdown';
 $('power-target').textContent=state.profile.host+' · '+(state.connection.address||state.profile.ip);
 $('power-description').textContent=reboot?'로봇의 Ubuntu를 재부팅합니다. 완료 후 자동으로 다시 연결합니다.':'로봇의 Ubuntu를 정상 종료합니다. ACT 불이 꺼진 뒤 전원 스위치를 끄세요.';
 $('power-support-text').textContent=state.manipulator?.present?'로봇이 멈췄고, 팔을 Off한 뒤 단단한 받침 위에 지지했어요':'로봇이 멈춘 것을 확인했어요';
 $('power-supported').checked=false;$('power-confirm').disabled=true;$('power-confirm').textContent=reboot?'Reboot':'Shutdown';show('power-modal',true);
}
$('robot-reboot').onclick=()=>openPower('reboot');$('robot-shutdown').onclick=()=>openPower('shutdown');$('power-cancel').onclick=closePower;
$('power-supported').onchange=()=>{$('power-confirm').disabled=!$('power-supported').checked;};
$('power-confirm').onclick=()=>act(async()=>{
 if(!$('power-supported').checked||!powerAction)return;const action=powerAction;$('power-confirm').disabled=true;
 try{await api('power',{action,confirmed:true,supported:true});closePower();toast('현재 로봇 IP·SSH 확인 중');}
 catch(e){$('power-confirm').disabled=false;throw e;}
});
window.addEventListener('keydown',e=>{
if(e.code==='Escape'){e.preventDefault();if(modal==='power')closePower();else if(modal==='radio-install'){$('radio-install-cancel').click();}else if(modal==='marker')closeMarker();else if(modal==='limits')closeLimits();else if(modal==='pause')act(resume);else pause();return;}
if(e.target.closest('input,textarea')||modal)return;
if(e.code==='Tab'&&!e.ctrlKey&&!e.altKey&&!e.metaKey){e.preventDefault();if(!e.repeat)act(()=>selectProfile(state?.manual_profile==='bold'?'safe':'bold'));return;}
if(state?.phase!=='playing')return;
const k={KeyW:'w',KeyS:'s',KeyA:'a',KeyD:'d'}[e.code];
if(k){e.preventDefault();if(!e.repeat&&owned){keys.add(k);highlight();if(state.mode!=='manual'||state.navigation.active)act(takeOver);else sendInput(true);}else if(!e.repeat)toast('이 창에서 플레이를 시작하세요.');}
else if(e.code==='KeyR'){e.preventDefault();if(!e.repeat)act(()=>stop(false,'R · 즉시 정지'));}
else if(e.code==='KeyM'&&!e.repeat){e.preventDefault();openMarker();}});
window.addEventListener('keyup',e=>{const k={KeyW:'w',KeyS:'s',KeyA:'a',KeyD:'d'}[e.code];if(k){keys.delete(k);highlight();sendInput(true);}});
for(const k of ['w','s','a','d']){const el=$('key-'+k);el.onpointerdown=e=>{if(!owned||modal||state?.phase!=='playing')return;e.preventDefault();el.setPointerCapture(e.pointerId);keys.add(k);highlight();if(state.mode!=='manual'||state.navigation.active)act(takeOver);else sendInput(true);};el.onpointerup=el.onpointercancel=()=>{keys.delete(k);highlight();sendInput(true);};}
function lostFocus(){clearKeys();if(owned&&state?.phase==='playing')act(()=>stop(true,'창 포커스 이탈 · 정지'));}
window.addEventListener('blur',lostFocus);document.addEventListener('visibilitychange',()=>{if(document.hidden)lostFocus();});
window.addEventListener('beforeunload',()=>{if(owned)fetch('/api/stop',{method:'POST',headers:{'Content-Type':'application/json','X-TurtleRider-Token':token},body:JSON.stringify({pause:true,reason:'화면 닫힘'}),keepalive:true}).catch(()=>{});});
let inputAgain=false;
async function sendInput(immediate=false){if(!owned||state?.phase!=='playing')return;if(postBusy){if(immediate)inputAgain=true;return;}postBusy=true;try{await api('input',{client,keys:[...keys],sequence:++sequence,sent_at:Date.now()/1000},250);}catch(e){if(state?.manual_profile!=='bold')clearKeys();}finally{postBusy=false;if(inputAgain){inputAgain=false;sendInput();}}}
setInterval(sendInput,80);
function updateLobby(){if(!state)return;const mode=selectedMode||state.kind;const demo=mode==='demo';$('robot-tab').classList.toggle('selected',!demo);$('demo-tab').classList.toggle('selected',demo);$('robot-number').disabled=demo||(state.connected&&state.kind==='robot');const c=state.connection,w=c.wifi;const ssh=demo||c.ssh===true;
$('wifi-info').textContent=demo?'데모':w?`${w.device} · ${w.connection} · ${w.ip||'주소 없음'}`:'연결 없음';
$('ping-info').textContent=demo?'—':c.address?`${c.address} · ${c.ping?.ms!=null?c.ping.ms.toFixed(1)+'ms':c.ping?.ok?'응답':c.ping?.restricted?'ping 권한 제한 · SSH로 확인':'ping 응답 없음'}`:'번호로 IP 검색 + ping';
$('ssh-info').textContent=demo?'—':ssh?`${state.profile.user}@${c.address||state.profile.ip} · 도메인 ${state.profile.domain} · 확인됨`:typeof c.ssh==='string'?c.ssh:'대기';
const busy=['installing','returning','powering','closing'].includes(state.phase),ready=state.connected&&state.kind===mode&&!busy&&!state.session;
show('play-button',ready);show('connect-button',!ready);show('disconnect-button',ready&&!demo);
const prep=state.arm_preparation||{};const armPreparing=!demo&&!!prep.busy;
$('play-button').disabled=armPreparing||!demo&&!!prep.error;$('play-button').innerHTML=armPreparing?'팔 제어 준비 중… <span>◌</span>':!demo&&prep.error?'팔 제어 준비 확인':'플레이 <span>▶</span>';
show('arm-prepare-progress',armPreparing);if(prep.percent==null)$('arm-prepare-progress').removeAttribute('value');else $('arm-prepare-progress').value=prep.percent;

$('connect-button').disabled=busy||state.phase==='connecting';$('robot-number').disabled=demo||busy||(state.connected&&state.kind==='robot');
$('demo-tab').disabled=busy;$('robot-tab').disabled=busy;
$('connect-button').innerHTML=state.phase==='connecting'?'로봇 찾는 중… <span>◌</span>':'번호로 찾기 <span>↗</span>';
$('connection-badge').textContent=state.phase==='powering'?'전원 작업 중':state.phase==='installing'?'설치 중':ready?'준비':state.phase==='connecting'?'확인 중':'대기';$('connection-badge').classList.toggle('ready',ready);
$('connection-message').textContent=state.phase==='error'||state.phase==='connecting'?c.stage:'';
if(state.auto_connect&&!state.connected&&state.phase!=='connecting')$('connection-message').textContent=(state.phase==='error'?c.stage+' · ':'')+state.retry_in+'초 후 자동 재시도';
if(armPreparing){$('connection-message').textContent=prep.status+(prep.percent==null?'':' '+prep.percent+'%')+' · '+(prep.elapsed||0)+'초 경과';$('connection-badge').textContent='팔 준비 중';$('connection-badge').classList.remove('ready');}else if(!demo&&prep.error)$('connection-message').textContent=prep.error;
show('robot-power',!demo);const powerReady=ready&&!demo&&c.ssh===true;
for(const id of ['robot-reboot','robot-shutdown'])$(id).disabled=!powerReady;
$('power-status').textContent=state.power?.error||state.power?.status||(powerReady?'로봇 Ubuntu 전원 관리':'SSH 연결 후 사용할 수 있습니다.');
$('power-status').classList.toggle('error',!!state.power?.error);$('exit-button').disabled=busy||!!state.session;
}
function updateMarkers(){const hash=JSON.stringify([state.markers,state.navigation.active,state.navigation.target]);if(hash===markerHash)return;markerHash=hash;$('markers').replaceChildren();$('marker-count').textContent=String(state.markers.length).padStart(2,'0');for(const m of state.markers){const row=document.createElement('div');row.className='marker-row';const icon=document.createElement('span');icon.className='marker-icon';icon.textContent=m.home?'⌂':'⚑';const info=document.createElement('div');info.className='marker-info';const name=document.createElement('b');name.textContent=m.home?'홈':m.name;const coords=document.createElement('small');coords.textContent=`${m.x.toFixed(2)}, ${m.y.toFixed(2)} · ${Math.round(m.yaw*180/Math.PI)}°`;info.append(name,coords);const go=document.createElement('button');go.className='marker-go';go.textContent=state.navigation.active&&state.navigation.target===m.id?'◌':'↗';go.title=m.name+'로 자율주행';go.disabled=state.navigation.active||state.navigation.cancel_pending;go.onclick=()=>act(async()=>{clearKeys();await api('navigate',{id:m.id});});row.append(icon,info,go);if(!m.home){const del=document.createElement('button');del.className='marker-delete';del.textContent='×';del.title='마커 삭제';del.disabled=state.navigation.active;del.onclick=()=>act(()=>api('markers/delete',{id:m.id}));row.append(del);}$('markers').append(row);}}
function update(){if(first){first=false;$('robot-number').value=String(state.robot_number||52);selectedMode=state.kind;}$('timer').textContent=String(Math.floor(state.elapsed/60)).padStart(2,'0')+':'+String(state.elapsed%60).padStart(2,'0');for(const profile of ['safe','bold']){$('profile-'+profile).setAttribute('aria-pressed',String((state.manual_profile||'safe')===profile));$('profile-'+profile).disabled=['starting','returning','closing'].includes(state.phase);}const inGame=['starting','playing','returning','closing'].includes(state.phase)||state.phase==='error'&&!!state.session;show('lobby',!inGame);show('game',inGame);document.querySelector('.header-controls').classList.toggle('hidden',!inGame);updateLobby();updateRadio();updateManipulator();$('session-title').textContent=inGame?(state.kind==='demo'?'데모':state.profile.host):(state.kind==='demo'?'데모':state.connected?'연결됨':'연결');$('startup-status').textContent=state.phase==='returning'?'초기 화면으로 돌아가는 중…':state.phase==='starting'?(state.events.at(-1)?.text||'연결 준비 중'):'카메라 연결 확인 중';
const event=state.events.at(-1);if(event&&event.level==='error'&&event.time!==update.lastError){update.lastError=event.time;toast(event.text,true);}
if(state.phase==='error'&&state.session&&!modal){modal='pause';show('pause-modal',true);}
if(!inGame){owned=false;$('camera').removeAttribute('src');if(modal&&modal!=='power'){for(const id of ['pause-modal','marker-modal','limits-modal','radio-install-modal'])show(id,false);modal=null;}return;}const demo=state.kind==='demo';show('demo-camera',demo);show('camera',!demo);if(!demo&&!$('camera').getAttribute('src'))$('camera').src='/api/camera.mjpg';show('camera-wait',['starting','returning'].includes(state.phase));const cameraStale=!demo&&(state.ages.camera??999)>2;show('camera-notice',cameraStale&&state.phase==='playing');$('feed-label').textContent=demo?'데모':'카메라';$('feed-fps').textContent=(cameraStale?'0':state.camera_fps||'--')+' FPS';const v=state.actual.linear||0,w=state.actual.angular||0,odomStale=(state.ages.odom??999)>.75;$('speed').textContent=odomStale?'—':Math.abs(v).toFixed(2);$('gear').textContent=odomStale?'—':v>.005?'D':v<-.005?'R':'N';$('kmh').textContent=odomStale?'— km/h':(Math.abs(v)*3.6).toFixed(2)+' km/h';$('turn-speed').textContent=odomStale?'— rad/s':w.toFixed(2)+' rad/s';[...$('speed-bars').children].forEach((el,i)=>el.classList.toggle('on',i<Math.abs(v)/Math.max(.01,v<0?state.limits?.backward||.26:state.limits?.forward||.26)*14));
$('drive-state').textContent=state.output_reason&&Math.abs(state.output?.linear||0)+Math.abs(state.output?.angular||0)>.001?'감속 중':state.mode==='waiting_tf'?'TF 안정 대기':state.blocked?'정지':state.mode==='navigation'?'자율주행':state.mode==='canceling'?'수동 전환 / 목표 취소':state.mode==='paused'?'일시정지':'수동 운전';$('drive-detail').textContent=state.mode==='waiting_tf'?(state.blocked||'센서 정상 확인 중')+' · 자동 재시도 대기':state.output_reason||state.blocked||(state.mode==='navigation'?`마커까지 ${state.navigation.distance==null?'계산 중':state.navigation.distance.toFixed(2)+'m'}`:state.navigation.status==='도착'?'도착':'');
$('manual-button').disabled=state.mode==='canceling';$('manual-button').textContent=state.navigation.active?'취소하고 수동 운전':'수동 운전';$('battery').textContent=demo?'데모':state.battery==null?'--':state.battery+'%';for(const [key,id] of [['scan','scan-health'],['tf','tf-health']]){const age=state.ages[key];$(id).textContent=age==null||age>60?'대기':Math.round(age*1000)+' ms';$(id).classList.toggle('stale',age>.3);}
if(state.pose){$('position').textContent=`X ${state.pose.x.toFixed(2)} · Y ${state.pose.y.toFixed(2)}`;$('heading').textContent=String(Math.round((state.pose.yaw*180/Math.PI+360)%360)).padStart(3,'0')+'°';if(!lastPose||Math.hypot(lastPose.x-state.pose.x,lastPose.y-state.pose.y)>.04){trail.push([state.pose.x,state.pose.y]);if(trail.length>650)trail.shift();lastPose={...state.pose};}}
$('map-size').textContent=state.map?state.map.explored.toFixed(1)+'m²':'새 지도';show('map-empty',!state.map);updateMarkers();if(state.map&&state.map.revision!==mapLoading){mapLoading=state.map.revision;const revision=mapLoading,meta=state.map,img=new Image();img.onload=()=>{if(revision>=mapRevision){mapImage=img;mapMeta=meta;mapRevision=revision;}};img.src='/api/map.png?r='+revision;}
}
async function poll(){try{const r=await fetch('/api/state');state=await r.json();update();}catch(e){if(state?.manual_profile!=='bold')clearKeys();if(!quitting){$('drive-state').textContent='연결 끊김';$('drive-detail').textContent='';$('speed').textContent='—';}}finally{if(!quitting)setTimeout(poll,170);}}
for(let i=0;i<14;i++)$('speed-bars').append(document.createElement('i'));
function canvasSize(canvas){const r=canvas.getBoundingClientRect(),scale=window.devicePixelRatio||1;const w=Math.round(r.width*scale),h=Math.round(r.height*scale);if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}return [w,h];}
function drawMap(){const c=$('map'),[w,h]=canvasSize(c);if(!w||!h)return;const ctx=c.getContext('2d');ctx.fillStyle='#1b1b1e';ctx.fillRect(0,0,w,h);ctx.strokeStyle='#ffffff0d';ctx.lineWidth=1;for(let x=0;x<w;x+=w/10){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke();}for(let y=0;y<h;y+=h/8){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.stroke();}if(!state?.map||!mapImage)return;const m=mapMeta||state.map,s=Math.min(w/m.width,h/m.height)*.85,ox=(w-m.width*s)/2,oy=(h-m.height*s)/2;ctx.imageSmoothingEnabled=false;ctx.globalAlpha=.88;ctx.filter='grayscale(1)';ctx.drawImage(mapImage,ox,oy,m.width*s,m.height*s);ctx.filter='none';ctx.globalAlpha=1;
function point(x,y){const dx=x-m.origin[0],dy=y-m.origin[1],a=m.origin[2],c=Math.cos(a),n=Math.sin(a);return [ox+(c*dx+n*dy)/m.resolution*s,oy+(m.height-(-n*dx+c*dy)/m.resolution)*s];}
function line(points,color,width){if(points.length<2)return;ctx.beginPath();points.forEach((p,i)=>{const q=point(...p);i?ctx.lineTo(...q):ctx.moveTo(...q);});ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
line(trail,'#f0ce4d66',2);line(state.path,'#fff0aa',2);for(const marker of state.markers){const p=point(marker.x,marker.y);ctx.fillStyle=marker.home?'#f6d64a':'#f2eeea';ctx.beginPath();ctx.arc(p[0],p[1],6,0,Math.PI*2);ctx.fill();ctx.strokeStyle='#151517';ctx.lineWidth=1.5;ctx.stroke();if(marker.home){ctx.font='20px sans-serif';ctx.fillText('⌂',p[0]+10,p[1]-7);}}
if(state.pose){const p=point(state.pose.x,state.pose.y);ctx.save();ctx.translate(...p);ctx.rotate(-state.pose.yaw+m.origin[2]);ctx.shadowColor='#e62429';ctx.shadowBlur=10;ctx.fillStyle='#f12931';ctx.beginPath();ctx.moveTo(15,0);ctx.lineTo(-10,-8);ctx.lineTo(-6,0);ctx.lineTo(-10,8);ctx.closePath();ctx.fill();ctx.restore();}}
function drawDemo(){const c=$('demo-camera'),[w,h]=canvasSize(c);if(!w||!h||!state?.world)return;const ctx=c.getContext('2d'),p=state.pose||{x:0,y:0,yaw:0};const horizon=h*.46;let g=ctx.createLinearGradient(0,0,0,horizon);g.addColorStop(0,'#6c6c70');g.addColorStop(1,'#c9c7c2');ctx.fillStyle=g;ctx.fillRect(0,0,w,horizon);g=ctx.createLinearGradient(0,horizon,0,h);g.addColorStop(0,'#949390');g.addColorStop(1,'#3c3c40');ctx.fillStyle=g;ctx.fillRect(0,horizon,w,h-horizon);
ctx.strokeStyle='#ffffff14';ctx.lineWidth=1;for(let i=-12;i<=12;i++){ctx.beginPath();ctx.moveTo(w/2+i*12,horizon);ctx.lineTo(w/2+i*w/6,h);ctx.stroke();}for(let i=1;i<13;i++){const y=horizon+(h-horizon)*(i/13)**2;ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.stroke();}
const rays=160;for(let i=0;i<rays;i++){const angle=RiderGeometry.cameraRay(p.yaw,i/rays),dx=Math.cos(angle),dy=Math.sin(angle);let hit=10,which=0;for(let t=.08;t<10;t+=.06){const x=p.x+dx*t,y=p.y+dy*t;const k=state.world.findIndex(r=>x>=r[0]&&x<=r[2]&&y>=r[1]&&y<=r[3]);if(k>=0){hit=t*Math.cos(angle-p.yaw);which=k;break;}}const size=Math.min(h*1.5,h*.72/hit),top=horizon-size*.58,x=i*w/rays;const shade=Math.round(Math.max(55,180-hit*13));ctx.fillStyle=which<4?`rgb(${shade+18},${shade+23},${shade+17})`:`rgb(${shade-8},${shade+4},${shade+8})`;ctx.fillRect(x,top,w/rays+1,size);ctx.fillStyle=which<4?'#ecebd91b':'#d7e0cc2b';ctx.fillRect(x,top,w/rays+1,3);ctx.fillStyle='#11111444';ctx.fillRect(x,top+size-4,w/rays+1,4);if(which<4&&Math.floor(i/11)%2===0){ctx.fillStyle='#15151b22';ctx.fillRect(x,top+size*.18,w/rays+1,size*.48);}}
const vignette=ctx.createRadialGradient(w/2,h/2,h*.15,w/2,h/2,w*.7);vignette.addColorStop(0,'#0000');vignette.addColorStop(1,'#09090c77');ctx.fillStyle=vignette;ctx.fillRect(0,0,w,h);}
function frame(){if(state&&['playing','starting'].includes(state.phase)){drawMap();if(state.kind==='demo')drawDemo();}requestAnimationFrame(frame);}poll();frame();
