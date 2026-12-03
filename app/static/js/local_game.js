(() => {
  'use strict';
  const boardEl = document.querySelector('#chess-board');
  if (!boardEl) return;
  const copy = JSON.parse(document.querySelector('#game-copy').textContent);
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const api = '/api/v1/local-games';
  const $ = id => document.getElementById(id);
  let game = null, selected = null, flipped = false, replayPly = null, soundOn = false;
  let dragging = null, timer = null;
  const labels = {w:copy.white,b:copy.black};
  const pieceName = {p:'pawn',n:'knight',b:'bishop',r:'rook',q:'queen',k:'king'};
  const pieceUrl = symbol => '/static/pieces/' + (symbol === symbol.toUpperCase() ? 'w' : 'b') + symbol.toLowerCase() + '.svg';
  const say = message => { $('game-status').textContent = message; };
  async function request(url, method='GET', body) {
    const response = await fetch(url,{method,headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'});
    const data = response.headers.get('content-type')?.includes('json') ? await response.json() : null;
    if (!response.ok) throw new Error(data?.error?.code || 'request_failed');
    return data;
  }
  function errorMessage(error) {
    if (error.message === 'illegal_move' || error.message === 'invalid_move') return copy.invalid_move;
    if (error.message === 'draw_not_claimable') return copy.no_claim;
    return copy.invalid_game + ' (' + error.message + ')';
  }
  function sound(capture=false) {
    if (!soundOn) return;
    try {const context = new AudioContext(), oscillator=context.createOscillator(), gain=context.createGain();
      oscillator.type='sine'; oscillator.frequency.value=capture?420:660; gain.gain.value=.035;
      oscillator.connect(gain);gain.connect(context.destination);oscillator.start();oscillator.stop(context.currentTime+.07);
      oscillator.onended=()=>context.close();}catch (_){}
  }
  function coordinates(index) {
    const file = flipped ? 7-index%8 : index%8;
    const rank = flipped ? index/8|0 : 7-(index/8|0);
    return 'abcdefgh'[file] + (rank+1);
  }
  function replayPosition() {
    if (replayPly === null || !game) return game;
    if (replayPly === game.moves.length) return game;
    const fen = replayPly===0 ? game.start_fen : game.moves[replayPly-1].fen;
    const pieces = {};
    const rows = fen.split(' ')[0].split('/');
    rows.forEach((row,r)=>{let file=0;for(const ch of row){if(/[1-8]/.test(ch)) file+=Number(ch);else pieces['abcdefgh'[file++]+(8-r)]=ch;}});
    return {...game,fen,pieces,legal:{},check:null,last_move:replayPly?game.moves[replayPly-1].uci:null};
  }
  function render() {
    const state = replayPosition();
    if (!state) return;
    boardEl.innerHTML='';
    for (let i=0;i<64;i++) {
      const sq=coordinates(i), file='abcdefgh'.indexOf(sq[0]), rank=Number(sq[1]);
      const cell=document.createElement('button');cell.type='button';cell.className='square '+((file+rank)%2?'light':'dark');
      cell.dataset.square=sq;cell.setAttribute('role','gridcell');cell.setAttribute('aria-label',sq+(state.pieces[sq]?' '+(state.pieces[sq]===state.pieces[sq].toUpperCase()?copy.white:copy.black)+' '+pieceName[state.pieces[sq].toLowerCase()]:''));
      if (state.last_move && [state.last_move.slice(0,2),state.last_move.slice(2,4)].includes(sq)) cell.classList.add('last-move');
      if (state.check===sq) cell.classList.add('in-check');
      if (selected===sq) cell.classList.add('selected');
      if (selected && game.legal[selected]?.some(m=>m.to===sq) && replayPly===null) cell.classList.add(state.pieces[sq]?'capture-target':'legal-target');
      if (state.pieces[sq]) {const img=document.createElement('img');img.src=pieceUrl(state.pieces[sq]);img.alt='';img.draggable=false;cell.draggable=replayPly===null && game.status==='active' && Boolean(game.legal[sq]?.length);cell.append(img);}
      if ((flipped?rank===8:rank===1)) {const label=document.createElement('span');label.className='file-label';label.textContent=sq[0];cell.append(label);}
      if ((flipped?file===7:file===0)) {const label=document.createElement('span');label.className='rank-label';label.textContent=rank;cell.append(label);}
      boardEl.append(cell);
    }
    $('top-label').textContent=flipped?copy.white:copy.black;
    $('bottom-label').textContent=flipped?copy.black:copy.white;
    $('top-clock').textContent=formatClock(flipped?game.white_ms:game.black_ms);
    $('bottom-clock').textContent=formatClock(flipped?game.black_ms:game.white_ms);
    $('claim-button').disabled=game.status!=='active'||!Object.values(game.claims||{}).some(Boolean)||replayPly!==null;
    $('agree-button').disabled=game.status!=='active'||replayPly!==null;
    $('resign-button').disabled=game.status!=='active'||replayPly!==null;
    $('pgn-export').disabled=false;$('fen-copy').disabled=false;
    const turn=game.turn==='white'?copy.white:copy.black;
    say(replayPly!==null?copy.replay+' '+replayPly+'/'+game.moves.length:game.status==='finished'?copy.game_over+' · '+game.result+' · '+game.reason:turn+' · '+game.version);
    const list=$('move-list');list.innerHTML='';
    game.moves.forEach((move,index)=>{const li=document.createElement('li');li.textContent=(index%2===0?Math.floor(index/2)+1+'. ':'')+move.san;li.className='history-ply'+(replayPly===index+1?' active':'');li.tabIndex=0;li.onclick=()=>{replayPly=index+1;selected=null;render()};list.append(li)});
    if (!game.moves.length) {const li=document.createElement('li');li.textContent=document.documentElement.lang==='ar'?'ابدأ المباراة لتظهر الحركات هنا.':'Moves appear here once play begins.';list.append(li);}
    for(const color of ['white','black']) {const box=$('captured-'+color);box.innerHTML='';for(const symbol of game.captures[color]){const img=document.createElement('img');img.src=pieceUrl(symbol);img.alt=pieceName[symbol.toLowerCase()];box.append(img);}}
  }
  function formatClock(ms) {if(ms===null)return '∞';const sec=Math.ceil(ms/1000);return String(Math.floor(sec/60)).padStart(2,'0')+':'+String(sec%60).padStart(2,'0');}
  async function load(id) {game=await request(api+'/'+id);replayPly=null;selected=null;localStorage.setItem('chess_nova_last_game',id);render();}
  async function create(body) {game=await request(api,'POST',body);replayPly=null;selected=null;localStorage.setItem('chess_nova_last_game',game.id);render();refreshSaved();}
  async function refreshSaved() {try {const data=await request(api);const box=$('saved-games');box.innerHTML='';for(const item of data.games){const button=document.createElement('button');button.type='button';button.className='saved-game';button.textContent=copy.resume_game+' · '+new Date(item.updated_at).toLocaleString();button.onclick=()=>load(item.id).catch(e=>say(errorMessage(e)));box.append(button)}}catch (_) {}}
  async function move(from,to,promotion) {if(!game||game.status!=='active'||replayPly!==null)return;
    const options=game.legal[from]?.filter(m=>m.to===to)||[];if(!options.length)return;
    if(options.some(m=>m.promotion)&&!promotion){showPromotion(from,to,options);return;}
    const chosen=options.find(m=>m.promotion===promotion)||options.find(m=>!m.promotion);if(!chosen)return;
    const captured=Boolean(game.pieces[to]) || (game.pieces[from]?.toLowerCase()==='p' && from[0]!==to[0]);
    try {game=await request(api+'/'+game.id+'/moves','POST',{uci:chosen.uci,version:game.version});selected=null;if($('auto-flip').checked)flipped=!flipped;sound(captured);render();refreshSaved();}catch(e){if(e.message==='stale_state'||e.message==='time_forfeit'){await load(game.id)}say(errorMessage(e));}
  }
  function showPromotion(from,to,options){const dialog=$('promotion-dialog'),container=dialog.querySelector('.promotion-options');container.innerHTML='';for(const option of options){const button=document.createElement('button');button.type='button';const img=document.createElement('img');img.src=pieceUrl(game.turn==='white'?option.promotion.toUpperCase():option.promotion);img.alt=pieceName[option.promotion];button.append(img);button.onclick=()=>{dialog.close();move(from,to,option.promotion)};container.append(button)}dialog.showModal();}
  boardEl.addEventListener('click',e=>{const cell=e.target.closest('.square');if(!cell||!game||replayPly!==null)return;const sq=cell.dataset.square,piece=game.pieces[sq];if(selected && game.legal[selected]?.some(m=>m.to===sq)){move(selected,sq);return}selected=piece&&((piece===piece.toUpperCase())===(game.turn==='white'))?sq:null;render();});
  boardEl.addEventListener('dragstart',e=>{const cell=e.target.closest('.square');if(!cell||!game?.legal[cell.dataset.square]?.length){e.preventDefault();return}dragging=cell.dataset.square;e.dataTransfer.setData('text/plain',dragging);e.dataTransfer.effectAllowed='move';});
  boardEl.addEventListener('dragover',e=>{if(e.target.closest('.square'))e.preventDefault()});
  boardEl.addEventListener('drop',e=>{e.preventDefault();const cell=e.target.closest('.square');const source=dragging||e.dataTransfer.getData('text/plain');if(cell&&source)move(source,cell.dataset.square);dragging=null;});
  let touchStart=null;boardEl.addEventListener('pointerdown',e=>{if(e.pointerType==='touch')touchStart=e.target.closest('.square')?.dataset.square});
  boardEl.addEventListener('pointerup',e=>{if(e.pointerType!=='touch'||!touchStart)return;const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('.square')?.dataset.square;if(target&&target!==touchStart)move(touchStart,target);touchStart=null});
  $('time-preset').onchange=()=>{$('custom-time').hidden=$('time-preset').value!=='custom'};
  $('new-game-form').onsubmit=async e=>{e.preventDefault();let preset=$('time-preset').value,body={};if(preset==='custom'){body.initial_seconds=Number($('custom-minutes').value)*60;body.increment_seconds=Number($('custom-increment').value)}else if(preset!=='none'){const [time,inc]=preset.split(':').map(Number);body={initial_seconds:time,increment_seconds:inc}}try{await create(body)}catch(err){say(errorMessage(err))}};
  $('flip-button').onclick=()=>{flipped=!flipped;selected=null;render()};
  $('focus-toggle').onclick=()=>{document.body.classList.toggle('focus-mode');$('focus-toggle').setAttribute('aria-pressed',String(document.body.classList.contains('focus-mode')))};
  $('sound-toggle').onclick=()=>{soundOn=!soundOn;$('sound-toggle').setAttribute('aria-pressed',String(soundOn));$('sound-toggle').textContent=copy.sound+': '+(soundOn?'ON':'OFF')};
  $('agree-button').onclick=async()=>{try{game=await request(api+'/'+game.id+'/finish','POST',{action:'agree_draw',version:game.version});render()}catch(e){say(errorMessage(e))}};
  $('claim-button').onclick=async()=>{try{game=await request(api+'/'+game.id+'/finish','POST',{action:'claim_draw',version:game.version});render()}catch(e){say(errorMessage(e))}};
  $('resign-button').onclick=()=>$('resign-dialog').showModal();
  document.querySelectorAll('#resign-dialog [data-color]').forEach(button=>button.onclick=async()=>{try{game=await request(api+'/'+game.id+'/finish','POST',{action:'resign',color:button.dataset.color,version:game.version});$('resign-dialog').close();render()}catch(e){say(errorMessage(e))}});
  document.querySelectorAll('.dialog-cancel').forEach(button=>button.onclick=()=>button.closest('dialog').close());
  $('replay-start').onclick=()=>{if(game){replayPly=0;render()}};
  $('replay-prev').onclick=()=>{if(game){replayPly=Math.max(0,(replayPly??game.moves.length)-1);render()}};
  $('replay-next').onclick=()=>{if(game){replayPly=Math.min(game.moves.length,(replayPly??game.moves.length)+1);render()}};
  $('replay-end').onclick=()=>{replayPly=null;render()};
  $('fen-copy').onclick=async()=>{if(game)await navigator.clipboard.writeText(replayPosition().fen)};
  $('pgn-export').onclick=()=>{if(game)location.href=api+'/'+game.id+'/pgn'};
  $('pgn-import').onclick=async()=>{try{game=await request(api+'/import','POST',{pgn:$('pgn-input').value});localStorage.setItem('chess_nova_last_game',game.id);replayPly=null;render();refreshSaved()}catch(e){say(errorMessage(e))}};
  async function tick(){if(!game||game.status!=='active'||game.initial_seconds===null||replayPly!==null)return;try{const next=await request(api+'/'+game.id);if(next.version!==game.version||next.status!==game.status){game=next;render()}else{game.white_ms=next.white_ms;game.black_ms=next.black_ms;$('top-clock').textContent=formatClock(flipped?game.white_ms:game.black_ms);$('bottom-clock').textContent=formatClock(flipped?game.black_ms:game.white_ms)}}catch(_){}}
  timer=setInterval(tick,1000);
  const last=new URLSearchParams(location.search).get('game') || localStorage.getItem('chess_nova_last_game');if(last)load(last).catch(()=>create({}));else create({});refreshSaved();
})();
