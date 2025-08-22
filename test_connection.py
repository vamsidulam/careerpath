import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import certifi

# Your MongoDB connection string
MONGO_URL = "mongodb+srv://vamsidulam11:Am5TNeH6YRnGuvLR@cluster0.4kq3vjn.mongodb.net/CareerMentor?retryWrites=true&w=majority&appName=Cluster0"

async def test_connection():
    try:
        print("Testing MongoDB connection...")
        print(f"URL: {MONGO_URL}")
        
        # Test connection
        client = AsyncIOMotorClient(MONGO_URL, tlsCAFile=certifi.where())
        
        # Test if we can connect
        await client.admin.command('ping')
        print("✅ Connection successful!")
        
        # List databases
        databases = await client.list_database_names()
        print(f"Available databases: {databases}")
        
        # Try to access CareerMentor database
        db = client.CareerMentor
        print(f"Database name: {db.name}")
        
        # List collections
        collections = await db.list_collection_names()
        print(f"Collections in CareerMentor: {collections}")
        
        # Test write operation
        test_collection = db.test_connection
        result = await test_collection.insert_one({"test": "connection", "timestamp": "now"})
        print(f"✅ Write test successful! Inserted ID: {result.inserted_id}")
        
        # Clean up test document
        await test_collection.delete_one({"_id": result.inserted_id})
        print("✅ Cleanup successful!")
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        print(f"Error type: {type(e).__name__}")
        
        # Check specific error types
        if "Authentication failed" in str(e):
            print("🔐 Authentication issue - check username/password")
        elif "ServerSelectionTimeoutError" in str(e):
            print("🌐 Network/connection timeout - check internet/firewall")
        elif "OperationFailure" in str(e):
            print("⚠️ Operation failed - check permissions")
        elif "TLS" in str(e):
            print("🔒 TLS/SSL issue - check certificate configuration")
    
    finally:
        if 'client' in locals():
            client.close()
            print("Connection closed.")

if __name__ == "__main__":
    asyncio.run(test_connection())
