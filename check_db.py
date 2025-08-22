import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import certifi

# MongoDB connection string
MONGO_URL = "mongodb+srv://vamsidulam11:Am5TNeH6YRnGuvLR@cluster0.4kq3vjn.mongodb.net/CareerMentor?retryWrites=true&w=majority&appName=Cluster0"

async def check_database():
    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(MONGO_URL, tlsCAFile=certifi.where())
        db = client.CareerMentor
        
        print("Connected to MongoDB successfully!")
        print(f"Database: {db.name}")
        
        # List all collections
        collections = await db.list_collection_names()
        print(f"\nCollections found: {collections}")
        
        # Check each collection for data
        for collection_name in collections:
            collection = db[collection_name]
            count = await collection.count_documents({})
            print(f"\nCollection '{collection_name}': {count} documents")
            
            if count > 0:
                # Show first few documents
                print("Sample documents:")
                async for doc in collection.find().limit(3):
                    print(f"  - {doc}")
        
        # Check if extracts collection has data
        if 'extracts' in collections:
            extracts = db.extracts
            extract_count = await extracts.count_documents({})
            print(f"\nExtracts collection: {extract_count} documents")
            
            if extract_count > 0:
                print("Recent extracts:")
                async for doc in extracts.find().sort("extracted_at", -1).limit(5):
                    print(f"  - URLs: {doc.get('linkedin_url', 'N/A')}, {doc.get('github_url', 'N/A')}, {doc.get('codechef_url', 'N/A')}")
                    print(f"    Extracted at: {doc.get('extracted_at', 'N/A')}")
                    print(f"    Has LinkedIn data: {doc.get('linkedin') is not None}")
                    print(f"    Has GitHub data: {doc.get('github_repos') is not None}")
                    print(f"    Has CodeChef data: {doc.get('codechef') is not None}")
                    print()
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

if __name__ == "__main__":
    asyncio.run(check_database())
