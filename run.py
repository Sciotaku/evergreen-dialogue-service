import uvicorn
import asyncio

async def main():
    config = uvicorn.Config("app.main:app", host="localhost", port=8000, reload=True)
    server = uvicorn.Server(config)
    await server.serve()

if __name__ == "__main__":
    asyncio.run(main())
