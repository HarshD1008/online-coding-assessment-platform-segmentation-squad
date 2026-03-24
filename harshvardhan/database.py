import motor.motor_asyncio
import os

# Use local MongoDB by default
MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://gifen51712_db_user:utEfkJG1suRDznQx@cluster0.uvybsmt.mongodb.net/")
client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URI)
db = client.plagiarism_platform

# Collections
submissions_collection = db.get_collection("submissions")
behavior_logs_collection = db.get_collection("behavior_logs")
