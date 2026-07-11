import os
import json
import uuid
from bson import ObjectId
from pymongo import MongoClient

class FallbackCollection:
    def __init__(self, db, name):
        self.db = db
        self.name = name

    def _get_data(self):
        return self.db._load_data().get(self.name, [])

    def _save_data(self, data):
        all_data = self.db._load_data()
        all_data[self.name] = data
        self.db._write_data(all_data)

    def _matches(self, doc, query):
        if not query:
            return True
        for k, v in query.items():
            if isinstance(v, dict) and '$in' in v:
                allowed_vals = [str(x) for x in v['$in']]
                if str(doc.get(k)) not in allowed_vals:
                    return False
                continue
            
            if isinstance(v, dict):
                if '$regex' in v:
                    import re
                    pattern = v['$regex']
                    options = v.get('$options', '')
                    val = str(doc.get(k, ''))
                    flags = re.IGNORECASE if 'i' in options else 0
                    if not re.search(pattern, val, flags):
                        return False
                    continue
                # For basic $ne, etc. if needed
                if '$ne' in v:
                    doc_val = doc.get(k)
                    val = v['$ne']
                    if str(doc_val) == str(val):
                        return False
                    continue

            # Standard comparison
            doc_val = doc.get(k)
            if isinstance(doc_val, ObjectId):
                doc_val = str(doc_val)
            if isinstance(v, ObjectId):
                v = str(v)
            if str(doc_val) != str(v):
                return False
        return True

    def find(self, query=None):
        query = query or {}
        docs = self._get_data()
        return [doc for doc in docs if self._matches(doc, query)]

    def find_one(self, query=None):
        query = query or {}
        docs = self._get_data()
        for doc in docs:
            if self._matches(doc, query):
                return doc
        return None

    def insert_one(self, document):
        doc = dict(document)
        if '_id' not in doc:
            doc['_id'] = str(uuid.uuid4())
        elif isinstance(doc['_id'], ObjectId):
            doc['_id'] = str(doc['_id'])
        
        for k, v in doc.items():
            if isinstance(v, ObjectId):
                doc[k] = str(v)
            elif isinstance(v, list):
                doc[k] = [str(x) if isinstance(x, ObjectId) else x for x in v]

        data = self._get_data()
        data.append(doc)
        self._save_data(data)
        
        class InsertOneResult:
            def __init__(self, inserted_id):
                self.inserted_id = inserted_id
        return InsertOneResult(doc['_id'])

    def update_one(self, query, update):
        query = query or {}
        data = self._get_data()
        matched = False
        for doc in data:
            if self._matches(doc, query):
                if '$set' in update:
                    for uk, uv in update['$set'].items():
                        if isinstance(uv, ObjectId):
                            uv = str(uv)
                        elif isinstance(uv, list):
                            uv = [str(x) if isinstance(x, ObjectId) else x for x in uv]
                        doc[uk] = uv
                else:
                    for uk, uv in update.items():
                        if isinstance(uv, ObjectId):
                            uv = str(uv)
                        elif isinstance(uv, list):
                            uv = [str(x) if isinstance(x, ObjectId) else x for x in uv]
                        doc[uk] = uv
                matched = True
                break
        
        if matched:
            self._save_data(data)
        
        class UpdateResult:
            def __init__(self, matched_count, modified_count):
                self.matched_count = matched_count
                self.modified_count = modified_count
        return UpdateResult(1 if matched else 0, 1 if matched else 0)

    def delete_one(self, query):
        query = query or {}
        data = self._get_data()
        deleted = False
        for idx, doc in enumerate(data):
            if self._matches(doc, query):
                data.pop(idx)
                deleted = True
                break
        if deleted:
            self._save_data(data)
            
        class DeleteResult:
            def __init__(self, deleted_count):
                self.deleted_count = deleted_count
        return DeleteResult(1 if deleted else 0)

    def count_documents(self, query=None):
        query = query or {}
        return len(self.find(query))


class FallbackDB:
    def __init__(self, filepath):
        self.filepath = filepath
        self._init_file()

    def _init_file(self):
        if not os.path.exists(self.filepath):
            with open(self.filepath, 'w') as f:
                json.dump({}, f)

    def _load_data(self):
        self._init_file()
        try:
            with open(self.filepath, 'r') as f:
                return json.load(f)
        except Exception:
            return {}

    def _write_data(self, data):
        with open(self.filepath, 'w') as f:
            json.dump(data, f, indent=4)

    def __getattr__(self, name):
        return FallbackCollection(self, name)

    def __getitem__(self, name):
        return FallbackCollection(self, name)


# Initialize DB Connection
client = None
db = None
use_fallback = False

mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
db_name = os.environ.get("MONGO_DB_NAME", "movie_booking_db")

try:
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
    # Ping to check connection
    client.admin.command('ping')
    db = client[db_name]
    print("Database: Connected to MongoDB at", mongo_uri)
except Exception as e:
    print(f"Database: MongoDB connection failed ({e}). Falling back to JSON-based DB.")
    fallback_filepath = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "db.json")
    db = FallbackDB(fallback_filepath)
    use_fallback = True


# Seeding Logic
def seed_database():
    # Only seed if Movies collection is empty
    if db.Movies.count_documents({}) == 0:
        print("Database is empty. Seeding sample data...")
        
        # 1. Users
        users = [
            {"_id": "u1", "name": "Admin", "email": "admin@movies.com", "phone": "1234567890", "password": "admin123", "role": "admin"},
            {"_id": "u2", "name": "Rahul Sharma", "email": "rahul@gmail.com", "phone": "9876543210", "password": "rahul123", "role": "customer"},
            {"_id": "u3", "name": "Priya Verma", "email": "priya@gmail.com", "phone": "8765432109", "password": "priya123", "role": "customer"}
        ]
        for u in users:
            db.Users.insert_one(u)

        # 2. Movies
        movies = [
            {
                "_id": "m1",
                "title": "Leo",
                "genre": "Action",
                "language": "Tamil",
                "duration": "2h 44m",
                "rating": "8.2",
                "releaseDate": "2026-06-01",
                "poster": "https://image.tmdb.org/t/p/w500/pVGBTKMwOqdvEZbjnFqJkSCAbzQ.jpg",
                "banner": "https://image.tmdb.org/t/p/original/pVGBTKMwOqdvEZbjnFqJkSCAbzQ.jpg",
                "trailer": "https://www.youtube.com/embed/co7AqR4hMec",
                "description": "An action-packed thriller following the journey of a mild-mannered cafe owner who becomes the target of a drug cartel.",
                "trending": False
            },
            {
                "_id": "m2",
                "title": "Pushpa 2",
                "genre": "Action",
                "language": "Telugu",
                "duration": "3h 10m",
                "rating": "8.5",
                "releaseDate": "2026-07-01",
                "poster": "https://image.tmdb.org/t/p/w500/bGE7spBpZEJxSTnGKu66EbKsAMY.jpg",
                "banner": "https://image.tmdb.org/t/p/original/bGE7spBpZEJxSTnGKu66EbKsAMY.jpg",
                "trailer": "https://www.youtube.com/embed/1kVPXsOBgIs",
                "description": "The epic conclusion to Pushpa Raj's rise through the ranks of the red sandalwood smuggling syndicate.",
                "trending": True
            },
            {
                "_id": "m3",
                "title": "Kalki 2898 AD",
                "genre": "Sci-Fi",
                "language": "Telugu",
                "duration": "3h",
                "rating": "8.9",
                "releaseDate": "2026-06-27",
                "poster": "https://image.tmdb.org/t/p/w500/g6vR61rO759y87pM9j6d06XFpS1.jpg",
                "banner": "https://image.tmdb.org/t/p/original/g6vR61rO759y87pM9j6d06XFpS1.jpg",
                "trailer": "https://www.youtube.com/embed/kQDd1AhGI90",
                "description": "A mythological sci-fi odyssey depicting the arrival of a modern avatar of Vishnu in a dystopian futuristic city.",
                "trending": True
            },
            {
                "_id": "m4",
                "title": "Jawan",
                "genre": "Action",
                "language": "Hindi",
                "duration": "2h 50m",
                "rating": "8.3",
                "releaseDate": "2023-09-07",
                "poster": "https://image.tmdb.org/t/p/w500/jE5SKPqgmcIe3TdFHz2nREuxobA.jpg",
                "banner": "https://image.tmdb.org/t/p/original/jE5SKPqgmcIe3TdFHz2nREuxobA.jpg",
                "trailer": "https://www.youtube.com/embed/COv527yI-54",
                "description": "A high-octane emotional thriller detailing a man's journey to clean up corruption in society and rectify system flaws.",
                "trending": False
            },
            {
                "_id": "m5",
                "title": "Avatar: The Way of Water",
                "genre": "Sci-Fi",
                "language": "English",
                "duration": "3h 12m",
                "rating": "8.7",
                "releaseDate": "2022-12-16",
                "poster": "https://image.tmdb.org/t/p/w500/t6HIqrRAclMCA60NsSmeqe9RmNV.jpg",
                "banner": "https://image.tmdb.org/t/p/original/t6HIqrRAclMCA60NsSmeqe9RmNV.jpg",
                "trailer": "https://www.youtube.com/embed/d9MyW72ELq0",
                "description": "Jake Sully and Ney'tiri have formed a family and are doing everything to stay together. However, they must leave their home and explore the regions of Pandora.",
                "trending": False
            },
            {
                "_id": "m6",
                "title": "Dune: Part Two",
                "genre": "Sci-Fi",
                "language": "English",
                "duration": "2h 46m",
                "rating": "8.8",
                "releaseDate": "2026-03-01",
                "poster": "https://image.tmdb.org/t/p/w500/8b8R8l88Qje9dn9OE8PY05Nez7S.jpg",
                "banner": "https://image.tmdb.org/t/p/original/8b8R8l88Qje9dn9OE8PY05Nez7S.jpg",
                "trailer": "https://www.youtube.com/embed/U2Qp5pL3yUM",
                "description": "Paul Atreides unites with Chani and the Fremen while seeking revenge against the conspirators who destroyed his family.",
                "trending": True
            },
            {
                "_id": "m7",
                "title": "Oppenheimer",
                "genre": "Drama",
                "language": "English",
                "duration": "3h 00m",
                "rating": "8.9",
                "releaseDate": "2023-07-21",
                "poster": "https://image.tmdb.org/t/p/w500/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg",
                "banner": "https://image.tmdb.org/t/p/original/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg",
                "trailer": "https://www.youtube.com/embed/uYPbbksJxIg",
                "description": "The story of American scientist J. Robert Oppenheimer and his role in the development of the atomic bomb.",
                "trending": True
            },
            {
                "_id": "m8",
                "title": "Spider-Man: No Way Home",
                "genre": "Action",
                "language": "English",
                "duration": "2h 28m",
                "rating": "8.6",
                "releaseDate": "2021-12-17",
                "poster": "https://image.tmdb.org/t/p/w500/1g0dhYtq4irTY1GPXvft6k4YLjm.jpg",
                "banner": "https://image.tmdb.org/t/p/original/1g0dhYtq4irTY1GPXvft6k4YLjm.jpg",
                "trailer": "https://www.youtube.com/embed/JfVOs4VSpmA",
                "description": "With Spider-Man's identity now revealed, Peter asks Doctor Strange for help. When a spell goes wrong, dangerous foes from other worlds start to appear.",
                "trending": False
            },
            {
                "_id": "m9",
                "title": "Pathaan",
                "genre": "Action",
                "language": "Hindi",
                "duration": "2h 26m",
                "rating": "8.0",
                "releaseDate": "2023-01-25",
                "poster": "https://image.tmdb.org/t/p/w500/yr9A3KGQlxBh3yW0cmglsr8aMIz.jpg",
                "banner": "https://image.tmdb.org/t/p/original/yr9A3KGQlxBh3yW0cmglsr8aMIz.jpg",
                "trailer": "https://www.youtube.com/embed/vqu4z34wENw",
                "description": "An Indian agent must face a rogue mercenary leader who has a deadly biological threat targeting his homeland.",
                "trending": False
            },
            {
                "_id": "m10",
                "title": "Kantara",
                "genre": "Drama",
                "language": "Kannada",
                "duration": "2h 30m",
                "rating": "8.4",
                "releaseDate": "2022-09-30",
                "poster": "https://image.tmdb.org/t/p/w500/sStJMvjVpSHZg4gGHZfKQpxAqEr.jpg",
                "banner": "https://image.tmdb.org/t/p/original/sStJMvjVpSHZg4gGHZfKQpxAqEr.jpg",
                "trailer": "https://www.youtube.com/embed/8FJEZy8MGIo",
                "description": "When greed paves the way for conflict between humans and nature, a rebellion arises in a coastal village where divine powers reside.",
                "trending": False
            },
            {
                "_id": "m11",
                "title": "RRR",
                "genre": "Action",
                "language": "Telugu",
                "duration": "3h 07m",
                "rating": "8.7",
                "releaseDate": "2022-03-24",
                "poster": "https://image.tmdb.org/t/p/w500/wE0sd21iLSarfMDHBuSPNXRXmMG.jpg",
                "banner": "https://image.tmdb.org/t/p/original/wE0sd21iLSarfMDHBuSPNXRXmMG.jpg",
                "trailer": "https://www.youtube.com/embed/NgBoMJy386M",
                "description": "A fictional story about two legendary revolutionaries and their journey away from home before they started fighting for their country in the 1920s.",
                "trending": True
            }
        ]
        for m in movies:
            db.Movies.insert_one(m)

        # 3. Theatres
        theatres = [
            {"_id": "t1", "theatreName": "PVR Cinemas", "city": "Hyderabad", "address": "Inorbit Mall, Madhapur", "screens": 5, "image": "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t2", "theatreName": "INOX", "city": "Bengaluru", "address": "Forum Mall, Koramangala", "screens": 4, "image": "https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t3", "theatreName": "Cinepolis", "city": "Chennai", "address": "Season Mall, Velachery", "screens": 6, "image": "https://images.unsplash.com/photo-1513151233558-d860c5398176?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t4", "theatreName": "PVR ICON", "city": "Mumbai", "address": "Phoenix Palladium, Lower Parel", "screens": 3, "image": "https://images.unsplash.com/photo-1485846234645-a62644f84728?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t5", "theatreName": "INOX Megaplex", "city": "Mumbai", "address": "Inorbit Mall, Malad", "screens": 3, "image": "https://images.unsplash.com/photo-1509198397868-475647b2a1e5?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t6", "theatreName": "Cinepolis VIP", "city": "Delhi NCR", "address": "DLF Avenue, Saket", "screens": 3, "image": "https://images.unsplash.com/photo-1536440136628-849c177e76a1?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t7", "theatreName": "Carnival Cinemas", "city": "Delhi NCR", "address": "Odeon, Connaught Place", "screens": 2, "image": "https://images.unsplash.com/photo-1478720143033-6a972678aa30?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t8", "theatreName": "PVR Superplex", "city": "Pune", "address": "Kumar Pacific Mall", "screens": 3, "image": "https://images.unsplash.com/photo-1524712245354-2c4e5e7124c5?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t9", "theatreName": "INOX Royal", "city": "Pune", "address": "Amanora Mall", "screens": 2, "image": "https://images.unsplash.com/photo-1585647347483-22b66260dfff?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t10", "theatreName": "Cinepolis Pearl", "city": "Hyderabad", "address": "Manjeera Mall, Kukatpally", "screens": 3, "image": "https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t11", "theatreName": "PVR Directors Cut", "city": "Bengaluru", "address": "Forum Rex Walk", "screens": 2, "image": "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=300&auto=format&fit=crop&q=60"},
            {"_id": "t12", "theatreName": "INOX National", "city": "Chennai", "address": "National Mall", "screens": 3, "image": "https://images.unsplash.com/photo-1485846234645-a62644f84728?w=300&auto=format&fit=crop&q=60"}
        ]
        for t in theatres:
            db.Theatres.insert_one(t)

        # 4. Screens
        screens = [
            {"_id": "s1", "theatreId": "t1", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s2", "theatreId": "t1", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s3", "theatreId": "t1", "screenName": "Screen 3", "totalSeats": 120},
            {"_id": "s4", "theatreId": "t1", "screenName": "Screen 4", "totalSeats": 100},
            {"_id": "s5", "theatreId": "t1", "screenName": "Screen 5", "totalSeats": 100},
            
            {"_id": "s6", "theatreId": "t2", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s7", "theatreId": "t2", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s8", "theatreId": "t2", "screenName": "Screen 3", "totalSeats": 100},
            {"_id": "s9", "theatreId": "t2", "screenName": "Screen 4", "totalSeats": 100},
            
            {"_id": "s10", "theatreId": "t3", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s11", "theatreId": "t3", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s12", "theatreId": "t3", "screenName": "Screen 3", "totalSeats": 120},
            {"_id": "s13", "theatreId": "t3", "screenName": "Screen 4", "totalSeats": 100},
            {"_id": "s14", "theatreId": "t3", "screenName": "Screen 5", "totalSeats": 100},
            {"_id": "s15", "theatreId": "t3", "screenName": "Screen 6", "totalSeats": 80},

            # t4: Mumbai PVR ICON
            {"_id": "s16", "theatreId": "t4", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s17", "theatreId": "t4", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s18", "theatreId": "t4", "screenName": "Screen 3", "totalSeats": 100},
            
            # t5: Mumbai INOX Megaplex
            {"_id": "s19", "theatreId": "t5", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s20", "theatreId": "t5", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s21", "theatreId": "t5", "screenName": "Screen 3", "totalSeats": 100},
            
            # t6: Delhi Cinepolis VIP
            {"_id": "s22", "theatreId": "t6", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s23", "theatreId": "t6", "screenName": "Screen 2", "totalSeats": 100},
            {"_id": "s24", "theatreId": "t6", "screenName": "Screen 3", "totalSeats": 80},
            
            # t7: Delhi Carnival Cinemas
            {"_id": "s25", "theatreId": "t7", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s26", "theatreId": "t7", "screenName": "Screen 2", "totalSeats": 100},
            
            # t8: Pune PVR Superplex
            {"_id": "s27", "theatreId": "t8", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s28", "theatreId": "t8", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s29", "theatreId": "t8", "screenName": "Screen 3", "totalSeats": 100},
            
            # t9: Pune INOX Royal
            {"_id": "s30", "theatreId": "t9", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s31", "theatreId": "t9", "screenName": "Screen 2", "totalSeats": 100},
            
            # t10: Hyderabad Cinepolis Pearl
            {"_id": "s32", "theatreId": "t10", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s33", "theatreId": "t10", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s34", "theatreId": "t10", "screenName": "Screen 3", "totalSeats": 100},
            
            # t11: Bengaluru PVR Directors Cut
            {"_id": "s35", "theatreId": "t11", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s36", "theatreId": "t11", "screenName": "Screen 2", "totalSeats": 100},
            
            # t12: Chennai INOX National
            {"_id": "s37", "theatreId": "t12", "screenName": "Screen 1", "totalSeats": 120},
            {"_id": "s38", "theatreId": "t12", "screenName": "Screen 2", "totalSeats": 120},
            {"_id": "s39", "theatreId": "t12", "screenName": "Screen 3", "totalSeats": 100}
        ]
        for s in screens:
            db.Screens.insert_one(s)

        # 5. Shows
        shows = [
            # Original shows
            {"_id": "sh1", "movieId": "m1", "theatreId": "t1", "screenId": "s1", "showDate": "2026-07-15", "showTime": "10:00 AM", "ticketPrice": 250},
            {"_id": "sh2", "movieId": "m2", "theatreId": "t2", "screenId": "s7", "showDate": "2026-07-15", "showTime": "2:00 PM", "ticketPrice": 300},
            {"_id": "sh3", "movieId": "m3", "theatreId": "t3", "screenId": "s12", "showDate": "2026-07-15", "showTime": "7:30 PM", "ticketPrice": 350},
            {"_id": "sh4", "movieId": "m1", "theatreId": "t2", "screenId": "s6", "showDate": "2026-07-15", "showTime": "6:00 PM", "ticketPrice": 220},
            {"_id": "sh5", "movieId": "m5", "theatreId": "t1", "screenId": "s3", "showDate": "2026-07-16", "showTime": "3:00 PM", "ticketPrice": 280},
            {"_id": "sh6", "movieId": "m4", "theatreId": "t3", "screenId": "s10", "showDate": "2026-07-16", "showTime": "1:00 PM", "ticketPrice": 200},
            
            # New shows to map across different locations/theatres
            # m1 (Leo)
            {"_id": "sh7", "movieId": "m1", "theatreId": "t12", "screenId": "s38", "showDate": "2026-07-15", "showTime": "3:00 PM", "ticketPrice": 200},
            {"_id": "sh8", "movieId": "m1", "theatreId": "t4", "screenId": "s16", "showDate": "2026-07-16", "showTime": "1:30 PM", "ticketPrice": 250},
            
            # m2 (Pushpa 2)
            {"_id": "sh9", "movieId": "m2", "theatreId": "t1", "screenId": "s2", "showDate": "2026-07-15", "showTime": "8:00 PM", "ticketPrice": 350},
            {"_id": "sh10", "movieId": "m2", "theatreId": "t5", "screenId": "s20", "showDate": "2026-07-16", "showTime": "4:45 PM", "ticketPrice": 320},
            {"_id": "sh11", "movieId": "m2", "theatreId": "t6", "screenId": "s22", "showDate": "2026-07-16", "showTime": "10:45 PM", "ticketPrice": 400},
            {"_id": "sh12", "movieId": "m2", "theatreId": "t8", "screenId": "s27", "showDate": "2026-07-17", "showTime": "1:30 PM", "ticketPrice": 280},
            
            # m3 (Kalki 2898 AD)
            {"_id": "sh13", "movieId": "m3", "theatreId": "t1", "screenId": "s3", "showDate": "2026-07-16", "showTime": "1:30 PM", "ticketPrice": 300},
            {"_id": "sh14", "movieId": "m3", "theatreId": "t4", "screenId": "s17", "showDate": "2026-07-16", "showTime": "8:00 PM", "ticketPrice": 400},
            {"_id": "sh15", "movieId": "m3", "theatreId": "t7", "screenId": "s25", "showDate": "2026-07-15", "showTime": "4:45 PM", "ticketPrice": 320},
            {"_id": "sh16", "movieId": "m3", "theatreId": "t11", "screenId": "s35", "showDate": "2026-07-15", "showTime": "10:45 PM", "ticketPrice": 450},
            
            # m4 (Jawan)
            {"_id": "sh17", "movieId": "m4", "theatreId": "t7", "screenId": "s26", "showDate": "2026-07-16", "showTime": "8:00 PM", "ticketPrice": 220},
            {"_id": "sh18", "movieId": "m4", "theatreId": "t9", "screenId": "s30", "showDate": "2026-07-17", "showTime": "10:00 AM", "ticketPrice": 180},
            
            # m5 (Avatar)
            {"_id": "sh19", "movieId": "m5", "theatreId": "t5", "screenId": "s19", "showDate": "2026-07-17", "showTime": "10:00 AM", "ticketPrice": 300},
            {"_id": "sh20", "movieId": "m5", "theatreId": "t2", "screenId": "s8", "showDate": "2026-07-16", "showTime": "8:00 PM", "ticketPrice": 250},
            
            # m6 (Dune 2)
            {"_id": "sh21", "movieId": "m6", "theatreId": "t4", "screenId": "s18", "showDate": "2026-07-15", "showTime": "4:45 PM", "ticketPrice": 350},
            {"_id": "sh22", "movieId": "m6", "theatreId": "t11", "screenId": "s36", "showDate": "2026-07-16", "showTime": "1:30 PM", "ticketPrice": 400},
            {"_id": "sh23", "movieId": "m6", "theatreId": "t6", "screenId": "s23", "showDate": "2026-07-15", "showTime": "8:00 PM", "ticketPrice": 420},
            {"_id": "sh24", "movieId": "m6", "theatreId": "t8", "screenId": "s28", "showDate": "2026-07-16", "showTime": "10:45 PM", "ticketPrice": 320},
            
            # m7 (Oppenheimer)
            {"_id": "sh25", "movieId": "m7", "theatreId": "t4", "screenId": "s16", "showDate": "2026-07-16", "showTime": "10:00 AM", "ticketPrice": 380},
            {"_id": "sh26", "movieId": "m7", "theatreId": "t6", "screenId": "s24", "showDate": "2026-07-16", "showTime": "1:30 PM", "ticketPrice": 450},
            {"_id": "sh27", "movieId": "m7", "theatreId": "t8", "screenId": "s29", "showDate": "2026-07-15", "showTime": "8:00 PM", "ticketPrice": 350},
            {"_id": "sh28", "movieId": "m7", "theatreId": "t2", "screenId": "s9", "showDate": "2026-07-15", "showTime": "4:45 PM", "ticketPrice": 300},
            
            # m8 (Spider-Man)
            {"_id": "sh29", "movieId": "m8", "theatreId": "t7", "screenId": "s25", "showDate": "2026-07-15", "showTime": "10:00 AM", "ticketPrice": 280},
            {"_id": "sh30", "movieId": "m8", "theatreId": "t12", "screenId": "s37", "showDate": "2026-07-16", "showTime": "8:00 PM", "ticketPrice": 250},
            {"_id": "sh31", "movieId": "m8", "theatreId": "t10", "screenId": "s32", "showDate": "2026-07-16", "showTime": "1:30 PM", "ticketPrice": 240},
            
            # m9 (Pathaan)
            {"_id": "sh32", "movieId": "m9", "theatreId": "t5", "screenId": "s21", "showDate": "2026-07-15", "showTime": "8:00 PM", "ticketPrice": 260},
            {"_id": "sh33", "movieId": "m9", "theatreId": "t10", "screenId": "s33", "showDate": "2026-07-15", "showTime": "4:45 PM", "ticketPrice": 220},
            
            # m10 (Kantara)
            {"_id": "sh34", "movieId": "m10", "theatreId": "t11", "screenId": "s35", "showDate": "2026-07-17", "showTime": "8:00 PM", "ticketPrice": 280},
            {"_id": "sh35", "movieId": "m10", "theatreId": "t9", "screenId": "s31", "showDate": "2026-07-17", "showTime": "4:45 PM", "ticketPrice": 220},
            
            # m11 (RRR)
            {"_id": "sh36", "movieId": "m11", "theatreId": "t1", "screenId": "s1", "showDate": "2026-07-17", "showTime": "4:45 PM", "ticketPrice": 350},
            {"_id": "sh37", "movieId": "m11", "theatreId": "t2", "screenId": "s6", "showDate": "2026-07-17", "showTime": "10:00 AM", "ticketPrice": 300},
            {"_id": "sh38", "movieId": "m11", "theatreId": "t3", "screenId": "s11", "showDate": "2026-07-17", "showTime": "8:00 PM", "ticketPrice": 320}
        ]
        for sh in shows:
            db.Shows.insert_one(sh)

        # 6. Bookings
        bookings = [
            {"_id": "b1", "userId": "u2", "showId": "sh1", "seats": ["A1", "A2"], "totalAmount": 500, "paymentMethod": "UPI", "status": "Confirmed"},
            {"_id": "b2", "userId": "u3", "showId": "sh2", "seats": ["C5", "C6", "C7"], "totalAmount": 900, "paymentMethod": "UPI", "status": "Confirmed"}
        ]
        for b in bookings:
            db.Bookings.insert_one(b)
        
        print("Database seeding completed successfully!")

    # Incremental Seeding for new movies, shows and reviews
    new_movies = [
        {
            "_id": "m12",
            "title": "Interstellar",
            "genre": "Sci-Fi",
            "language": "English",
            "duration": "2h 49m",
            "rating": "8.6",
            "releaseDate": "2014-11-07",
            "poster": "https://image.tmdb.org/t/p/w500/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg",
            "banner": "https://image.tmdb.org/t/p/original/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg",
            "trailer": "https://www.youtube.com/embed/zSWdZVtXT7E",
            "description": "A team of explorers travel through a wormhole in space in an attempt to ensure humanity's survival.",
            "trending": True
        },
        {
            "_id": "m13",
            "title": "Avengers: Endgame",
            "genre": "Action",
            "language": "English",
            "duration": "3h 01m",
            "rating": "8.4",
            "releaseDate": "2019-04-26",
            "poster": "https://image.tmdb.org/t/p/w500/or06FN3Dka5tukK1e9sl16pB3iy.jpg",
            "banner": "https://image.tmdb.org/t/p/original/or06FN3Dka5tukK1e9sl16pB3iy.jpg",
            "trailer": "https://www.youtube.com/embed/TcMBFSGVi1c",
            "description": "After the devastating events of Avengers: Infinity War, the universe is in ruins. With the help of remaining allies, the Avengers assemble once more.",
            "trending": True
        },
        {
            "_id": "m14",
            "title": "K.G.F: Chapter 2",
            "genre": "Action",
            "language": "Kannada",
            "duration": "2h 48m",
            "rating": "8.4",
            "releaseDate": "2022-04-14",
            "poster": "https://image.tmdb.org/t/p/w500/4HpZOdjQz8aIqZNJlf4Dxm4Cokj.jpg",
            "banner": "https://image.tmdb.org/t/p/original/4HpZOdjQz8aIqZNJlf4Dxm4Cokj.jpg",
            "trailer": "https://www.youtube.com/embed/jqbE7m052Y0",
            "description": "In the blood-drenched Kolar Gold Fields, Rocky's name strikes fear into his foes. His allies look up to him, but the government sees him as a threat.",
            "trending": True
        },
        {
            "_id": "m15",
            "title": "La La Land",
            "genre": "Drama",
            "language": "English",
            "duration": "2h 08m",
            "rating": "8.0",
            "releaseDate": "2016-12-09",
            "poster": "https://image.tmdb.org/t/p/w500/uDO8zWDhfWwoFdKS4fzkUJt0Rf0.jpg",
            "banner": "https://image.tmdb.org/t/p/original/uDO8zWDhfWwoFdKS4fzkUJt0Rf0.jpg",
            "trailer": "https://www.youtube.com/embed/0pdqf4P9MB8",
            "description": "While navigating their careers in Los Angeles, a pianist and an actress fall in love while attempting to reconcile their aspirations for the future.",
            "trending": False
        },
        {
            "_id": "m16",
            "title": "Animal",
            "genre": "Action",
            "language": "Hindi",
            "duration": "3h 24m",
            "rating": "7.2",
            "releaseDate": "2023-12-01",
            "poster": "https://image.tmdb.org/t/p/w500/hr9rjFHmJbkOsDadIpv90YJXCII.jpg",
            "banner": "https://image.tmdb.org/t/p/original/hr9rjFHmJbkOsDadIpv90YJXCII.jpg",
            "trailer": "https://www.youtube.com/embed/D3yE6J-P9go",
            "description": "A father-son bond is tested when a son's fierce love pushes him to wage a brutal war against his father's enemies.",
            "trending": False
        },
        {
            "_id": "m17",
            "title": "Kantara: Chapter 1",
            "genre": "Drama",
            "language": "Kannada",
            "duration": "2h 30m",
            "rating": "8.5",
            "releaseDate": "2026-10-01",
            "poster": "https://image.tmdb.org/t/p/w500/sStJMvjVpSHZg4gGHZfKQpxAqEr.jpg",
            "banner": "https://image.tmdb.org/t/p/original/sStJMvjVpSHZg4gGHZfKQpxAqEr.jpg",
            "trailer": "https://www.youtube.com/embed/8FJEZy8MGIo",
            "description": "A prequel saga exploring the ancient legend and divine origin of the village's guardian deity in the forest land.",
            "trending": True
        }
    ]

    for m in new_movies:
        if not db.Movies.find_one({"_id": m["_id"]}):
            db.Movies.insert_one(m)
            print(f"Incremental Seed: Added movie {m['title']}")
        else:
            # Update poster/banner to TMDB URLs if still using unsplash
            existing = db.Movies.find_one({"_id": m["_id"]})
            if existing and "unsplash" in (existing.get("poster") or ""):
                db.Movies.update_one({"_id": m["_id"]}, {"$set": {"poster": m["poster"], "banner": m["banner"]}})
                print(f"Incremental Seed: Updated poster for {m['title']}")

    # Migrate and correct all movies (m1-m17) to verified TMDB poster URLs
    poster_map = {
        "m1": {"poster": "https://image.tmdb.org/t/p/w500/sv1BmbzF9MLVVREPU4jQBMxBl4e.jpg", "banner": "https://image.tmdb.org/t/p/original/sv1BmbzF9MLVVREPU4jQBMxBl4e.jpg"},
        "m2": {"poster": "https://image.tmdb.org/t/p/w500/uByCHJa3eaCL0SgFGDYYLlsVggC.jpg", "banner": "https://image.tmdb.org/t/p/original/uByCHJa3eaCL0SgFGDYYLlsVggC.jpg"},
        "m3": {"poster": "https://image.tmdb.org/t/p/w500/4P3K5medethmTlsuN7UN5bmnATq.jpg", "banner": "https://image.tmdb.org/t/p/original/4P3K5medethmTlsuN7UN5bmnATq.jpg"},
        "m4": {"poster": "https://image.tmdb.org/t/p/w500/gc3Ul6EtVYKgjBuYAaD8U2qIcSl.jpg", "banner": "https://image.tmdb.org/t/p/original/gc3Ul6EtVYKgjBuYAaD8U2qIcSl.jpg"},
        "m5": {"poster": "https://image.tmdb.org/t/p/w500/t6HIqrRAclMCA60NsSmeqe9RmNV.jpg", "banner": "https://image.tmdb.org/t/p/original/t6HIqrRAclMCA60NsSmeqe9RmNV.jpg"},
        "m6": {"poster": "https://image.tmdb.org/t/p/w500/1pdfLvkbY9ohJlCjQH2CZjjYVvJ.jpg", "banner": "https://image.tmdb.org/t/p/original/1pdfLvkbY9ohJlCjQH2CZjjYVvJ.jpg"},
        "m7": {"poster": "https://image.tmdb.org/t/p/w500/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg", "banner": "https://image.tmdb.org/t/p/original/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg"},
        "m8": {"poster": "https://image.tmdb.org/t/p/w500/1g0dhYtq4irTY1GPXvft6k4YLjm.jpg", "banner": "https://image.tmdb.org/t/p/original/1g0dhYtq4irTY1GPXvft6k4YLjm.jpg"},
        "m9": {"poster": "https://image.tmdb.org/t/p/w500/yr9A3KGQlxBh3yW0cmglsr8aMIz.jpg", "banner": "https://image.tmdb.org/t/p/original/yr9A3KGQlxBh3yW0cmglsr8aMIz.jpg"},
        "m10": {"poster": "https://image.tmdb.org/t/p/w500/njLrsTMxiUfnqOvWegFT3e2Sj6T.jpg", "banner": "https://image.tmdb.org/t/p/original/njLrsTMxiUfnqOvWegFT3e2Sj6T.jpg"},
        "m11": {"poster": "https://image.tmdb.org/t/p/w500/wgUjL661geFnD5n30ABOKph9GvN.jpg", "banner": "https://image.tmdb.org/t/p/original/wgUjL661geFnD5n30ABOKph9GvN.jpg"},
        "m12": {"poster": "https://image.tmdb.org/t/p/w500/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg", "banner": "https://image.tmdb.org/t/p/original/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg"},
        "m13": {"poster": "https://image.tmdb.org/t/p/w500/or06FN3Dka5tukK1e9sl16pB3iy.jpg", "banner": "https://image.tmdb.org/t/p/original/or06FN3Dka5tukK1e9sl16pB3iy.jpg"},
        "m14": {"poster": "https://image.tmdb.org/t/p/w500/lf7OnfKZnMgNh9b98764tqSocGK.jpg", "banner": "https://image.tmdb.org/t/p/original/lf7OnfKZnMgNh9b98764tqSocGK.jpg"},
        "m15": {"poster": "https://image.tmdb.org/t/p/w500/uDO8zWDhfWwoFdKS4fzkUJt0Rf0.jpg", "banner": "https://image.tmdb.org/t/p/original/uDO8zWDhfWwoFdKS4fzkUJt0Rf0.jpg"},
        "m16": {"poster": "https://image.tmdb.org/t/p/w500/w3BgSplZt0Cptu9ZqNs3cZz3BIY.jpg", "banner": "https://image.tmdb.org/t/p/original/w3BgSplZt0Cptu9ZqNs3cZz3BIY.jpg"},
        "m17": {"poster": "https://image.tmdb.org/t/p/w500/mmiULSYTYK1gK7S7eLm8pyER0du.jpg", "banner": "https://image.tmdb.org/t/p/original/mmiULSYTYK1gK7S7eLm8pyER0du.jpg"},
    }
    for mid, urls in poster_map.items():
        existing = db.Movies.find_one({"_id": mid})
        if existing and (existing.get("poster") != urls["poster"] or existing.get("banner") != urls["banner"]):
            db.Movies.update_one({"_id": mid}, {"$set": urls})
            print(f"Poster Migration: Updated {mid} to verified TMDB poster")

    new_shows = [
        {"_id": "sh39", "movieId": "m12", "theatreId": "t1", "screenId": "s1", "showDate": "2026-07-16", "showTime": "06:00 PM", "ticketPrice": 250},
        {"_id": "sh40", "movieId": "m12", "theatreId": "t2", "screenId": "s6", "showDate": "2026-07-16", "showTime": "09:00 PM", "ticketPrice": 280},
        {"_id": "sh41", "movieId": "m13", "theatreId": "t3", "screenId": "s10", "showDate": "2026-07-15", "showTime": "02:30 PM", "ticketPrice": 300},
        {"_id": "sh42", "movieId": "m13", "theatreId": "t4", "screenId": "s16", "showDate": "2026-07-16", "showTime": "06:00 PM", "ticketPrice": 350},
        {"_id": "sh43", "movieId": "m14", "theatreId": "t10", "screenId": "s32", "showDate": "2026-07-15", "showTime": "07:30 PM", "ticketPrice": 250},
        {"_id": "sh44", "movieId": "m14", "theatreId": "t2", "screenId": "s7", "showDate": "2026-07-15", "showTime": "04:30 PM", "ticketPrice": 250},
        {"_id": "sh45", "movieId": "m15", "theatreId": "t11", "screenId": "s35", "showDate": "2026-07-17", "showTime": "06:00 PM", "ticketPrice": 300},
        {"_id": "sh46", "movieId": "m16", "theatreId": "t6", "screenId": "s22", "showDate": "2026-07-15", "showTime": "09:30 PM", "ticketPrice": 250},
        {"_id": "sh47", "movieId": "m17", "theatreId": "t9", "screenId": "s30", "showDate": "2026-07-16", "showTime": "07:30 PM", "ticketPrice": 250}
    ]

    for sh in new_shows:
        if not db.Shows.find_one({"_id": sh["_id"]}):
            db.Shows.insert_one(sh)
            print(f"Incremental Seed: Added show {sh['_id']}")

    # Seed Reviews
    if db.Reviews.count_documents({}) == 0:
        sample_reviews = [
            {
                "_id": "r1",
                "movieId": "m1",
                "userId": "u2",
                "userName": "Rahul Sharma",
                "rating": 8.0,
                "comment": "Unbelievable background score and action sequences! Anirudh and Lokesh did a brilliant job.",
                "createdAt": "2026-07-10T12:00:00"
            },
            {
                "_id": "r2",
                "movieId": "m12",
                "userId": "u2",
                "userName": "Rahul Sharma",
                "rating": 10.0,
                "comment": "Mind-bending masterpiece. Christopher Nolan's absolute best with Hans Zimmer's haunting organ score.",
                "createdAt": "2026-07-10T14:30:00"
            },
            {
                "_id": "r3",
                "movieId": "m12",
                "userId": "u3",
                "userName": "Priya Verma",
                "rating": 9.0,
                "comment": "A visually spectacular epic that leaves you thinking for days. Truly cinematic experience.",
                "createdAt": "2026-07-11T09:15:00"
            },
            {
                "_id": "r4",
                "movieId": "m2",
                "userId": "u3",
                "userName": "Priya Verma",
                "rating": 8.0,
                "comment": "Pushpa Raj rules the screen again! Solid masala entertainer with high energy.",
                "createdAt": "2026-07-11T10:45:00"
            },
            {
                "_id": "r5",
                "movieId": "m13",
                "userId": "u2",
                "userName": "Rahul Sharma",
                "rating": 9.0,
                "comment": "The perfect culmination of an 11-year journey. The portals scene still gives goosebumps!",
                "createdAt": "2026-07-11T11:00:00"
            }
        ]
        for r in sample_reviews:
            db.Reviews.insert_one(r)
            print(f"Incremental Seed: Added sample review for {r['movieId']}")

    # Migrate theatres to include images
    theatre_images = {
        "t1": "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=300&auto=format&fit=crop&q=60",
        "t2": "https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=300&auto=format&fit=crop&q=60",
        "t3": "https://images.unsplash.com/photo-1513151233558-d860c5398176?w=300&auto=format&fit=crop&q=60",
        "t4": "https://images.unsplash.com/photo-1485846234645-a62644f84728?w=300&auto=format&fit=crop&q=60",
        "t5": "https://images.unsplash.com/photo-1509198397868-475647b2a1e5?w=300&auto=format&fit=crop&q=60",
        "t6": "https://images.unsplash.com/photo-1536440136628-849c177e76a1?w=300&auto=format&fit=crop&q=60",
        "t7": "https://images.unsplash.com/photo-1478720143033-6a972678aa30?w=300&auto=format&fit=crop&q=60",
        "t8": "https://images.unsplash.com/photo-1524712245354-2c4e5e7124c5?w=300&auto=format&fit=crop&q=60",
        "t9": "https://images.unsplash.com/photo-1585647347483-22b66260dfff?w=300&auto=format&fit=crop&q=60",
        "t10": "https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=300&auto=format&fit=crop&q=60",
        "t11": "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=300&auto=format&fit=crop&q=60",
        "t12": "https://images.unsplash.com/photo-1485846234645-a62644f84728?w=300&auto=format&fit=crop&q=60",
    }
    for tid, img_url in theatre_images.items():
        existing = db.Theatres.find_one({"_id": tid})
        if existing and not existing.get("image"):
            db.Theatres.update_one({"_id": tid}, {"$set": {"image": img_url}})
            print(f"Theatre Migration: Added image for {tid}")

# Seed on import
seed_database()
