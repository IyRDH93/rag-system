import uvicorn
import os

if __name__ == "__main__":
    # This allows running the app via 'python -m app'
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
