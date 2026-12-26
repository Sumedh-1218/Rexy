"""Launch the loopback-only development server."""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8765,
                access_log=False, ws_max_size=65536)
