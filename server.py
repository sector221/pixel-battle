from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import json
import asyncio
from datetime import datetime

app = FastAPI()

SIZE = 64
COOLDOWN_SECONDS = 5

# Белый холст (все пиксели белые)
canvas = [[255, 255, 255] for _ in range(SIZE * SIZE)]

# Время последней установки для каждого игрока
last_place = {}


def set_pixel(x, y, r, g, b, user_id):
    idx = y * SIZE + x
    now = datetime.now().timestamp()

    if user_id in last_place:
        if now - last_place[user_id] < COOLDOWN_SECONDS:
            return False

    canvas[idx] = [r, g, b]
    last_place[user_id] = now
    return True


class ConnectionManager:
    def __init__(self):
        self.active_connections = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass


manager = ConnectionManager()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)

    # Отправляем холст новому игроку
    await websocket.send_json({
        "type": "init",
        "pixels": canvas
    })

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            if message["type"] == "place_pixel":
                user_id = message.get("user_id", "unknown")
                x = message["x"]
                y = message["y"]
                r = message["r"]
                g = message["g"]
                b = message["b"]

                if set_pixel(x, y, r, g, b, user_id):
                    await manager.broadcast({
                        "type": "pixel_update",
                        "x": x, "y": y, "r": r, "g": g, "b": b
                    })
                    await websocket.send_json({"type": "success"})
                else:
                    await websocket.send_json({"type": "cooldown"})
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# HTML код игры (прямо здесь, без отдельных файлов!)
HTML_CODE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <title>Pixel Battle</title>
    <style>
        * { user-select: none; margin: 0; padding: 0; box-sizing: border-box; }
        body { background: #0a0a0a; font-family: Arial; overflow: hidden; height: 100vh; }
        .app { display: flex; flex-direction: column; height: 100%; }
        .canvas-container { flex: 1; overflow: hidden; position: relative; background: #1a1a1a; touch-action: none; }
        .canvas-wrapper { position: relative; transform-origin: 0 0; cursor: grab; }
        .canvas-wrapper:active { cursor: grabbing; }
        canvas { display: block; image-rendering: crisp-edges; image-rendering: pixelated; background: white; }
        .control-panel { background: #0f0f0f; padding: 12px; border-top: 1px solid #222; }
        .color-palette { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-bottom: 12px; }
        .color-btn { width: 44px; height: 44px; border-radius: 12px; border: 2px solid #333; cursor: pointer; }
        .color-btn.selected { border-color: white; transform: scale(1.05); }
        .status-bar { display: flex; justify-content: space-between; background: #141414; padding: 8px 12px; border-radius: 12px; margin-bottom: 12px; }
        .cooldown { font-weight: bold; }
        .cooldown.ready { color: #44ff44; }
        .cooldown.waiting { color: #ff4444; }
        .preview-box { width: 28px; height: 28px; border-radius: 8px; border: 2px solid white; }
        .selected-color-preview { display: flex; align-items: center; gap: 8px; }
        .stats { font-size: 12px; color: #666; }
        .position-info { font-size: 11px; color: #555; text-align: center; margin-top: 8px; }
        .connection-status { font-size: 10px; padding: 4px 8px; border-radius: 20px; background: #1a1a1a; }
        .connection-status.connected { color: #44ff44; }
        .connection-status.disconnected { color: #ff4444; }
    </style>
</head>
<body>
<div class="app">
    <div class="canvas-container" id="canvasContainer">
        <div class="canvas-wrapper" id="canvasWrapper">
            <canvas id="pixelCanvas" width="640" height="640"></canvas>
        </div>
    </div>
    <div class="control-panel">
        <div class="status-bar">
            <div class="selected-color-preview"><span style="color:#888">🎨 Цвет:</span><div class="preview-box" id="colorPreview"></div></div>
            <div class="cooldown ready" id="cooldownText">✅ Готов</div>
            <div class="stats" id="statsText">0/4096</div>
            <div class="connection-status disconnected" id="connStatus">🔴</div>
        </div>
        <div class="color-palette" id="colorPalette"></div>
        <div class="position-info" id="positionInfo">👆 Зажми и двигай | Нажми на пиксель</div>
    </div>
</div>
<script>
    const SIZE = 64;
    const PIXEL_SIZE = 10;

    function rgbToHex(r,g,b){return '#'+[r,g,b].map(x=>{const h=x.toString(16);return h.length===1?'0'+h:h;}).join('');}

    const COLORS = [
        {name:'Чёрный',hex:'#000000',rgb:{r:0,g:0,b:0}},
        {name:'Белый',hex:'#FFFFFF',rgb:{r:255,g:255,b:255}},
        {name:'Красный',hex:'#FF0000',rgb:{r:255,g:0,b:0}},
        {name:'Зелёный',hex:'#00FF00',rgb:{r:0,g:255,b:0}},
        {name:'Синий',hex:'#0000FF',rgb:{r:0,g:0,b:255}},
        {name:'Жёлтый',hex:'#FFFF00',rgb:{r:255,g:255,b:0}},
        {name:'Фиолетовый',hex:'#8800FF',rgb:{r:136,g:0,b:255}},
        {name:'Оранжевый',hex:'#FF8800',rgb:{r:255,g:136,b:0}},
        {name:'Розовый',hex:'#FF66CC',rgb:{r:255,g:102,b:204}},
        {name:'Голубой',hex:'#00CCFF',rgb:{r:0,g:204,b:255}},
        {name:'Серый',hex:'#888888',rgb:{r:136,g:136,b:136}},
        {name:'Коричневый',hex:'#884400',rgb:{r:136,g:68,b:0}}
    ];

    let canvas = Array(SIZE).fill().map(()=>Array(SIZE).fill({r:255,g:255,b:255}));
    let selectedColor = COLORS[2];
    let ws = null;
    let userId = Math.random().toString(36).substring(2,15);
    let lastPlaceTime = 0;
    let cooldownInterval = null;

    let scale = 1.5;
    let offsetX = 0, offsetY = 0;
    let isDragging = false;
    let dragStart = {x:0,y:0};

    const canvasEl = document.getElementById('pixelCanvas');
    const ctx = canvasEl.getContext('2d');
    const wrapper = document.getElementById('canvasWrapper');

    function connectWebSocket(){
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        ws = new WebSocket(`${protocol}//${location.host}/ws`);
        ws.onopen = ()=>{ document.getElementById('connStatus').className='connection-status connected'; document.getElementById('connStatus').innerHTML='🟢'; };
        ws.onmessage = (e)=>{
            const data = JSON.parse(e.data);
            if(data.type === 'init'){
                for(let y=0;y<SIZE;y++) for(let x=0;x<SIZE;x++){ const idx=y*SIZE+x; canvas[y][x]={r:data.pixels[idx][0],g:data.pixels[idx][1],b:data.pixels[idx][2]}; }
                drawCanvas();
            } else if(data.type === 'pixel_update'){
                canvas[data.y][data.x] = {r:data.r,g:data.g,b:data.b};
                drawPixel(data.x,data.y);
            } else if(data.type === 'cooldown'){
                showMessage('⏳ Подожди 5 сек!','#ff4444');
            } else if(data.type === 'success'){
                showMessage('✅ Пиксель поставлен!','#44ff44');
            }
        };
        ws.onclose = ()=>{ document.getElementById('connStatus').className='connection-status disconnected'; document.getElementById('connStatus').innerHTML='🔴'; setTimeout(connectWebSocket,3000); };
    }

    function drawPixel(x,y){ const p=canvas[y][x]; ctx.fillStyle=rgbToHex(p.r,p.g,p.b); ctx.fillRect(x*PIXEL_SIZE,y*PIXEL_SIZE,PIXEL_SIZE,PIXEL_SIZE); updateStats(); }
    function drawCanvas(){ for(let y=0;y<SIZE;y++) for(let x=0;x<SIZE;x++){ const p=canvas[y][x]; ctx.fillStyle=rgbToHex(p.r,p.g,p.b); ctx.fillRect(x*PIXEL_SIZE,y*PIXEL_SIZE,PIXEL_SIZE,PIXEL_SIZE); } updateStats(); }
    function updateStats(){ let colored=0; for(let y=0;y<SIZE;y++) for(let x=0;x<SIZE;x++){ const p=canvas[y][x]; if(!(p.r===255&&p.g===255&&p.b===255)) colored++; } document.getElementById('statsText').innerHTML=`${colored}/${SIZE*SIZE}`; }

    function placePixel(x,y,colorRgb){
        if(!ws || ws.readyState !== WebSocket.OPEN){ showMessage('❌ Нет связи!','#ff4444'); return; }
        ws.send(JSON.stringify({type:"place_pixel",user_id:userId,x:x,y:y,r:colorRgb.r,g:colorRgb.g,b:colorRgb.b}));
        lastPlaceTime = Date.now();
        startCooldownTimer();
    }

    function showMessage(text,color){ const el=document.getElementById('positionInfo'); el.innerHTML=text; el.style.color=color; setTimeout(()=>{ el.innerHTML='👆 Зажми и двигай | Нажми на пиксель'; el.style.color='#555'; },1500); }

    function getPixelFromClick(e){
        const rect=wrapper.getBoundingClientRect();
        let cx,cy;
        if(e.touches){ cx=e.touches[0].clientX; cy=e.touches[0].clientY; }
        else{ cx=e.clientX; cy=e.clientY; }
        const relX=(cx-rect.left)/scale;
        const relY=(cy-rect.top)/scale;
        const px=Math.floor(relX/PIXEL_SIZE);
        const py=Math.floor(relY/PIXEL_SIZE);
        if(px>=0 && px<SIZE && py>=0 && py<SIZE) return {x:px,y:py};
        return null;
    }

    function handleCanvasClick(e){ if(isDragging) return; const p=getPixelFromClick(e); if(p) placePixel(p.x,p.y,selectedColor.rgb); }

    function updateTransform(){ wrapper.style.transform=`translate(${offsetX}px, ${offsetY}px) scale(${scale})`; }
    function getEventPoint(e){ if(e.touches) return {x:e.touches[0].clientX,y:e.touches[0].clientY}; return {x:e.clientX,y:e.clientY}; }
    function startDrag(e){ isDragging=true; const p=getEventPoint(e); dragStart={x:p.x-offsetX,y:p.y-offsetY}; wrapper.style.cursor='grabbing'; e.preventDefault(); }
    function onDrag(e){ if(!isDragging) return; const p=getEventPoint(e); offsetX=p.x-dragStart.x; offsetY=p.y-dragStart.y; updateTransform(); e.preventDefault(); }
    function endDrag(){ isDragging=false; wrapper.style.cursor='grab'; }
    function handleWheel(e){ e.preventDefault(); let ns=scale+(e.deltaY>0?-0.15:0.15); ns=Math.min(3,Math.max(0.3,ns)); const rect=wrapper.getBoundingClientRect(); const cx=e.clientX-rect.left, cy=e.clientY-rect.top; const old=scale; scale=ns; const ratio=scale/old; offsetX=cx-(cx-offsetX)*ratio; offsetY=cy-(cy-offsetY)*ratio; updateTransform(); }

    function buildColorPalette(){
        const palette=document.getElementById('colorPalette');
        palette.innerHTML='';
        COLORS.forEach(c=>{
            const btn=document.createElement('div');
            btn.className='color-btn';
            btn.style.backgroundColor=c.hex;
            if(c.hex===selectedColor.hex) btn.classList.add('selected');
            btn.onclick=(e)=>{ e.stopPropagation(); selectedColor=c; document.getElementById('colorPreview').style.backgroundColor=selectedColor.hex; document.querySelectorAll('.color-btn').forEach(b=>b.classList.remove('selected')); btn.classList.add('selected'); showMessage(`🎨 ${c.name}`,'#ffdd44'); };
            palette.appendChild(btn);
        });
    }

    function updateCooldownDisplay(){}
    function startCooldownTimer(){}

    function init(){
        buildColorPalette();
        document.getElementById('colorPreview').style.backgroundColor=selectedColor.hex;
        wrapper.addEventListener('mousedown',startDrag);
        window.addEventListener('mousemove',onDrag);
        window.addEventListener('mouseup',endDrag);
        wrapper.addEventListener('click',handleCanvasClick);
        wrapper.addEventListener('touchstart',startDrag);
        wrapper.addEventListener('touchend',(e)=>{ endDrag(); if(!isDragging) handleCanvasClick(e); });
        window.addEventListener('touchmove',onDrag);
        wrapper.addEventListener('wheel',handleWheel,{passive:false});
        updateTransform();
        connectWebSocket();
        for(let y=0;y<SIZE;y++) for(let x=0;x<SIZE;x++) canvas[y][x]={r:255,g:255,b:255};
        drawCanvas();
    }
    init();
</script>
</body>
</html>
"""


@app.get("/")
async def get():
    return HTMLResponse(HTML_CODE)


if __name__ == "__main__":
    import uvicorn

    print("🚀 Сервер запущен!")
    print("📱 Открой в браузере: http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)