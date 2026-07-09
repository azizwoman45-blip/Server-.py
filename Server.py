    from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.staticfiles import StaticFiles
    import json, sqlite3, os, uuid

    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    os.makedirs("uploads", exist_ok=True)
    app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

    conn = sqlite3.connect('blackchild.db', check_same_thread=False)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, from_user TEXT, to_user TEXT, type TEXT, text TEXT, file_url TEXT, time DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()

    class ConnectionManager:
        def __init__(self): self.active_connections: dict = {}
        async def connect(self, websocket: WebSocket, user_id: str): await websocket.accept(); self.active_connections[user_id] = websocket
        def disconnect(self, user_id: str): 
            if user_id in self.active_connections: del self.active_connections[user_id]
        async def send_to(self, message: str, to_user: str):
            if to_user in self.active_connections: await self.active_connections[to_user].send_text(message)
    manager = ConnectionManager()

    @app.websocket("/ws/{user_id}")
    async def websocket_endpoint(websocket: WebSocket, user_id: str):
        await manager.connect(websocket, user_id)
        try:
            while True:
                data = await websocket.receive_text()
                msg = json.loads(data)
                c.execute("INSERT INTO messages (from_user, to_user, type, text, file_url) VALUES (?,?,?,?,?)",(msg["from"], msg["to"], msg["type"], msg.get("text",""), msg.get("file","")))
                conn.commit()
                await manager.send_to(data, msg["to"])
        except WebSocketDisconnect: manager.disconnect(user_id)

    @app.post("/upload")
    async def upload(file: UploadFile = File(...)):
        file_id = str(uuid.uuid4()) + "_" + file.filename
        with open(f"uploads/{file_id}", "wb") as buffer: buffer.write(await file.read())
        return {"url": f"/uploads/{file_id}"}
