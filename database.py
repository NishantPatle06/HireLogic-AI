from pymongo import MongoClient
from config import Config

client = MongoClient(Config.MONGO_URI)
# In PyMongo, if you provide the db name in the URI, get_default_database() returns it.
# E.g., mongodb://localhost:27017/hiregenie_ai -> hiregenie_ai
db = client.get_default_database()

# Optional: define helper functions to get specific collections
def get_collection(name):
    return db[name]
