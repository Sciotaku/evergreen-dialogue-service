import uvicorn
import asyncio
import os

async def main():
    # Get environment (default to production)
    environment = os.getenv("ENVIRONMENT", "production")
    
    config = uvicorn.Config(
        "app.main:app", 
        host="0.0.0.0",  # Listen on all interfaces
        port=8000,
        reload=(environment == "development"),  # Only reload in development
        workers=4 if environment == "production" else 1,  # Multiple workers in production
        log_level="info"
    )
    server = uvicorn.Server(config)
    await server.serve()

if __name__ == "__main__":
    asyncio.run(main())