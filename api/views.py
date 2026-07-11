import datetime
import uuid
from bson import ObjectId
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.views.decorators.csrf import csrf_exempt
from .db import db

# Helper to serialize PyMongo documents safely to JSON
def clean_doc(doc):
    if doc is None:
        return None
    if isinstance(doc, list):
        return [clean_doc(d) for d in doc]
    new_doc = dict(doc)
    if '_id' in new_doc:
        new_doc['_id'] = str(new_doc['_id'])
    for k, v in new_doc.items():
        if isinstance(v, ObjectId):
            new_doc[k] = str(v)
        elif isinstance(v, list):
            new_doc[k] = [str(x) if isinstance(x, ObjectId) else x for x in v]
    return new_doc

# Auth helper: checks the Authorization header
def get_auth_user(request):
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        token = auth_header.split(' ')[1]
        user = db.Users.find_one({"_id": token})
        return user
    return None

# ==========================================
# Authentication APIs
# ==========================================

@csrf_exempt
@api_view(['POST'])
def register(request):
    data = request.data
    email = data.get('email')
    password = data.get('password')
    name = data.get('name')
    phone = data.get('phone', '')
    role = data.get('role', 'customer')

    if not email or not password or not name:
        return Response({"error": "Name, email, and password are required"}, status=status.HTTP_400_BAD_REQUEST)

    existing = db.Users.find_one({"email": email})
    if existing:
        return Response({"error": "User with this email already exists"}, status=status.HTTP_400_BAD_REQUEST)

    user_id = str(uuid.uuid4())
    user_doc = {
        "_id": user_id,
        "name": name,
        "email": email,
        "phone": phone,
        "password": password,
        "role": role
    }
    db.Users.insert_one(user_doc)
    
    return Response({
        "message": "User registered successfully",
        "token": user_id,
        "user": {
            "id": user_id,
            "name": name,
            "email": email,
            "role": role
        }
    }, status=status.HTTP_201_CREATED)

@csrf_exempt
@api_view(['POST'])
def login(request):
    data = request.data
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return Response({"error": "Email and password are required"}, status=status.HTTP_400_BAD_REQUEST)

    user = db.Users.find_one({"email": email, "password": password})
    if not user:
        return Response({"error": "Invalid email or password"}, status=status.HTTP_401_UNAUTHORIZED)

    return Response({
        "message": "Login successful",
        "token": str(user['_id']),
        "user": {
            "id": str(user['_id']),
            "name": user['name'],
            "email": user['email'],
            "role": user['role']
        }
    })

@csrf_exempt
@api_view(['POST'])
def logout_view(request):
    return Response({"message": "Logout successful"})

@csrf_exempt
@api_view(['GET', 'PUT'])
def profile(request):
    user = get_auth_user(request)
    if not user:
        return Response({"error": "Unauthorized"}, status=status.HTTP_401_UNAUTHORIZED)

    if request.method == 'GET':
        return Response(clean_doc(user))

    elif request.method == 'PUT':
        data = request.data
        updates = {}
        if 'name' in data:
            updates['name'] = data['name']
        if 'phone' in data:
            updates['phone'] = data['phone']
        if 'password' in data:
            updates['password'] = data['password']

        if updates:
            db.Users.update_one({"_id": user['_id']}, {"$set": updates})
            updated_user = db.Users.find_one({"_id": user['_id']})
            return Response(clean_doc(updated_user))
        return Response(clean_doc(user))

# ==========================================
# Movie APIs
# ==========================================

@csrf_exempt
@api_view(['GET', 'POST'])
def movies_list(request):
    if request.method == 'GET':
        query = {}
        search_query = request.GET.get('q')
        if search_query:
            query['title'] = {"$regex": search_query, "$options": "i"}
        
        city = request.GET.get('city')
        if city:
            # Find theatres in this city
            theatres = db.Theatres.find({"city": {"$regex": f"^{city}$", "$options": "i"}})
            theatre_ids = [str(t['_id']) for t in theatres]
            # Find shows in these theatres
            shows = db.Shows.find({"theatreId": {"$in": theatre_ids}})
            movie_ids = list(set([sh.get('movieId') for sh in shows if sh.get('movieId')]))
            query['_id'] = {"$in": movie_ids}
        
        movies = db.Movies.find(query)
        return Response(clean_doc(movies))

    elif request.method == 'POST':
        # Admin check
        user = get_auth_user(request)
        if not user or user.get('role') != 'admin':
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        data = request.data
        movie_doc = {
            "title": data.get('title'),
            "genre": data.get('genre'),
            "language": data.get('language'),
            "duration": data.get('duration', '2h'),
            "rating": data.get('rating', '5.0'),
            "releaseDate": data.get('releaseDate', ''),
            "poster": data.get('poster', ''),
            "banner": data.get('banner', ''),
            "trailer": data.get('trailer', ''),
            "description": data.get('description', '')
        }
        res = db.Movies.insert_one(movie_doc)
        movie_doc['_id'] = res.inserted_id
        return Response(clean_doc(movie_doc), status=status.HTTP_201_CREATED)

@csrf_exempt
@api_view(['GET'])
def movie_search(request):
    search_query = request.GET.get('q', '')
    movies = db.Movies.find({"title": {"$regex": search_query, "$options": "i"}})
    return Response(clean_doc(movies))

@csrf_exempt
@api_view(['GET', 'PUT', 'DELETE'])
def movie_detail(request, movie_id):
    movie = db.Movies.find_one({"_id": movie_id})
    if not movie:
        return Response({"error": "Movie not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response(clean_doc(movie))

    # Admin actions below
    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    if request.method == 'PUT':
        data = request.data
        updates = {
            "title": data.get('title', movie.get('title')),
            "genre": data.get('genre', movie.get('genre')),
            "language": data.get('language', movie.get('language')),
            "duration": data.get('duration', movie.get('duration')),
            "rating": data.get('rating', movie.get('rating')),
            "releaseDate": data.get('releaseDate', movie.get('releaseDate')),
            "poster": data.get('poster', movie.get('poster')),
            "banner": data.get('banner', movie.get('banner')),
            "trailer": data.get('trailer', movie.get('trailer')),
            "description": data.get('description', movie.get('description'))
        }
        db.Movies.update_one({"_id": movie_id}, {"$set": updates})
        updated = db.Movies.find_one({"_id": movie_id})
        return Response(clean_doc(updated))

    elif request.method == 'DELETE':
        db.Movies.delete_one({"_id": movie_id})
        return Response({"message": "Movie deleted successfully"})

@csrf_exempt
@api_view(['GET'])
def movies_by_genre(request, genre):
    movies = db.Movies.find({"genre": {"$regex": f"^{genre}$", "$options": "i"}})
    return Response(clean_doc(movies))

@csrf_exempt
@api_view(['GET'])
def movies_by_language(request, language):
    movies = db.Movies.find({"language": {"$regex": f"^{language}$", "$options": "i"}})
    return Response(clean_doc(movies))

# ==========================================
# Theatre APIs
# ==========================================

@csrf_exempt
@api_view(['GET', 'POST'])
def theatres_list(request):
    if request.method == 'GET':
        theatres = db.Theatres.find({})
        return Response(clean_doc(theatres))

    elif request.method == 'POST':
        user = get_auth_user(request)
        if not user or user.get('role') != 'admin':
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        data = request.data
        theatre_doc = {
            "theatreName": data.get('theatreName'),
            "city": data.get('city'),
            "address": data.get('address'),
            "screens": int(data.get('screens', 1))
        }
        res = db.Theatres.insert_one(theatre_doc)
        theatre_doc['_id'] = res.inserted_id
        
        # Automatically create Screens for this theatre
        for idx in range(1, theatre_doc['screens'] + 1):
            db.Screens.insert_one({
                "theatreId": str(theatre_doc['_id']),
                "screenName": f"Screen {idx}",
                "totalSeats": 120
            })
            
        return Response(clean_doc(theatre_doc), status=status.HTTP_201_CREATED)

@csrf_exempt
@api_view(['GET', 'PUT', 'DELETE'])
def theatre_detail(request, theatre_id):
    theatre = db.Theatres.find_one({"_id": theatre_id})
    if not theatre:
        return Response({"error": "Theatre not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response(clean_doc(theatre))

    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    if request.method == 'PUT':
        data = request.data
        updates = {
            "theatreName": data.get('theatreName', theatre.get('theatreName')),
            "city": data.get('city', theatre.get('city')),
            "address": data.get('address', theatre.get('address')),
            "screens": int(data.get('screens', theatre.get('screens')))
        }
        db.Theatres.update_one({"_id": theatre_id}, {"$set": updates})
        updated = db.Theatres.find_one({"_id": theatre_id})
        return Response(clean_doc(updated))

    elif request.method == 'DELETE':
        db.Theatres.delete_one({"_id": theatre_id})
        # Delete associated screens and shows
        db.Screens.delete_one({"theatreId": theatre_id})
        db.Shows.delete_one({"theatreId": theatre_id})
        return Response({"message": "Theatre deleted successfully"})

# ==========================================
# Screen APIs
# ==========================================

@csrf_exempt
@api_view(['GET', 'POST'])
def screens_list(request):
    if request.method == 'GET':
        query = {}
        theatre_id = request.GET.get('theatreId')
        if theatre_id:
            query['theatreId'] = theatre_id
        screens = db.Screens.find(query)
        return Response(clean_doc(screens))

    elif request.method == 'POST':
        user = get_auth_user(request)
        if not user or user.get('role') != 'admin':
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        data = request.data
        screen_doc = {
            "theatreId": data.get('theatreId'),
            "screenName": data.get('screenName', 'Screen 1'),
            "totalSeats": int(data.get('totalSeats', 120))
        }
        res = db.Screens.insert_one(screen_doc)
        screen_doc['_id'] = res.inserted_id
        return Response(clean_doc(screen_doc), status=status.HTTP_201_CREATED)

@csrf_exempt
@api_view(['GET', 'PUT', 'DELETE'])
def screen_detail(request, screen_id):
    screen = db.Screens.find_one({"_id": screen_id})
    if not screen:
        return Response({"error": "Screen not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response(clean_doc(screen))

    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    if request.method == 'PUT':
        data = request.data
        updates = {
            "theatreId": data.get('theatreId', screen.get('theatreId')),
            "screenName": data.get('screenName', screen.get('screenName')),
            "totalSeats": int(data.get('totalSeats', screen.get('totalSeats')))
        }
        db.Screens.update_one({"_id": screen_id}, {"$set": updates})
        updated = db.Screens.find_one({"_id": screen_id})
        return Response(clean_doc(updated))

    elif request.method == 'DELETE':
        db.Screens.delete_one({"_id": screen_id})
        return Response({"message": "Screen deleted successfully"})

# ==========================================
# Show APIs
# ==========================================

@csrf_exempt
@api_view(['GET', 'POST'])
def shows_list(request):
    if request.method == 'GET':
        shows = db.Shows.find({})
        # Populate movie, theatre, and screen details for display
        detailed_shows = []
        for sh in shows:
            movie = db.Movies.find_one({"_id": sh.get('movieId')})
            theatre = db.Theatres.find_one({"_id": sh.get('theatreId')})
            screen = db.Screens.find_one({"_id": sh.get('screenId')})
            
            show_detail = dict(sh)
            show_detail['movie'] = clean_doc(movie)
            show_detail['theatre'] = clean_doc(theatre)
            show_detail['screen'] = clean_doc(screen)
            detailed_shows.append(show_detail)
            
        return Response(clean_doc(detailed_shows))

    elif request.method == 'POST':
        user = get_auth_user(request)
        if not user or user.get('role') != 'admin':
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        data = request.data
        show_doc = {
            "movieId": data.get('movieId'),
            "theatreId": data.get('theatreId'),
            "screenId": data.get('screenId'),
            "showDate": data.get('showDate'),
            "showTime": data.get('showTime'),
            "ticketPrice": float(data.get('ticketPrice', 150))
        }
        res = db.Shows.insert_one(show_doc)
        show_doc['_id'] = res.inserted_id
        return Response(clean_doc(show_doc), status=status.HTTP_201_CREATED)

@csrf_exempt
@api_view(['GET', 'PUT', 'DELETE'])
def show_detail(request, show_id):
    show = db.Shows.find_one({"_id": show_id})
    if not show:
        return Response({"error": "Show not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        movie = db.Movies.find_one({"_id": show.get('movieId')})
        theatre = db.Theatres.find_one({"_id": show.get('theatreId')})
        screen = db.Screens.find_one({"_id": show.get('screenId')})
        
        detail = dict(show)
        detail['movie'] = clean_doc(movie)
        detail['theatre'] = clean_doc(theatre)
        detail['screen'] = clean_doc(screen)
        return Response(clean_doc(detail))

    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    if request.method == 'PUT':
        data = request.data
        updates = {
            "movieId": data.get('movieId', show.get('movieId')),
            "theatreId": data.get('theatreId', show.get('theatreId')),
            "screenId": data.get('screenId', show.get('screenId')),
            "showDate": data.get('showDate', show.get('showDate')),
            "showTime": data.get('showTime', show.get('showTime')),
            "ticketPrice": float(data.get('ticketPrice', show.get('ticketPrice')))
        }
        db.Shows.update_one({"_id": show_id}, {"$set": updates})
        updated = db.Shows.find_one({"_id": show_id})
        return Response(clean_doc(updated))

    elif request.method == 'DELETE':
        db.Shows.delete_one({"_id": show_id})
        return Response({"message": "Show deleted successfully"})

@csrf_exempt
@api_view(['GET'])
def shows_by_movie(request, movie_id):
    shows = db.Shows.find({"movieId": movie_id})
    detailed_shows = []
    for sh in shows:
        theatre = db.Theatres.find_one({"_id": sh.get('theatreId')})
        screen = db.Screens.find_one({"_id": sh.get('screenId')})
        
        show_detail = dict(sh)
        show_detail['theatre'] = clean_doc(theatre)
        show_detail['screen'] = clean_doc(screen)
        detailed_shows.append(show_detail)
    return Response(clean_doc(detailed_shows))

@csrf_exempt
@api_view(['GET'])
def shows_by_theatre(request, theatre_id):
    shows = db.Shows.find({"theatreId": theatre_id})
    detailed_shows = []
    for sh in shows:
        movie = db.Movies.find_one({"_id": sh.get('movieId')})
        screen = db.Screens.find_one({"_id": sh.get('screenId')})
        
        show_detail = dict(sh)
        show_detail['movie'] = clean_doc(movie)
        show_detail['screen'] = clean_doc(screen)
        detailed_shows.append(show_detail)
    return Response(clean_doc(detailed_shows))

# ==========================================
# Seat & Booking APIs
# ==========================================

@csrf_exempt
@api_view(['GET'])
def seats_list(request, show_id):
    show = db.Shows.find_one({"_id": show_id})
    if not show:
        return Response({"error": "Show not found"}, status=status.HTTP_404_NOT_FOUND)

    screen = db.Screens.find_one({"_id": show.get('screenId')})
    total_seats = screen.get('totalSeats', 120) if screen else 120

    # Get booked seats
    bookings = db.Bookings.find({"showId": show_id, "status": "Confirmed"})
    booked_seats = []
    for b in bookings:
        booked_seats.extend(b.get('seats', []))

    return Response({
        "showId": show_id,
        "totalSeats": total_seats,
        "bookedSeats": booked_seats
    })

@csrf_exempt
@api_view(['POST', 'PUT'])
def book_seats(request):
    # Retrieve user session
    user = get_auth_user(request)
    data = request.data
    user_id = data.get('userId') or (str(user['_id']) if user else None)
    
    if not user_id:
        return Response({"error": "Unauthorized"}, status=status.HTTP_401_UNAUTHORIZED)

    show_id = data.get('showId')
    seats = data.get('seats', [])
    payment_method = data.get('paymentMethod', 'UPI')
    total_amount = float(data.get('totalAmount', 0))

    if not show_id or not seats:
        return Response({"error": "Show ID and seats are required"}, status=status.HTTP_400_BAD_REQUEST)

    # Verify seats are not already booked
    existing_bookings = db.Bookings.find({"showId": show_id, "status": "Confirmed"})
    booked_seats = set()
    for b in existing_bookings:
        booked_seats.update(b.get('seats', []))

    for s in seats:
        if s in booked_seats:
            return Response({"error": f"Seat {s} is already booked"}, status=status.HTTP_400_BAD_REQUEST)

    # Confirm booking
    booking_id = str(uuid.uuid4())
    booking_doc = {
        "_id": booking_id,
        "userId": user_id,
        "showId": show_id,
        "seats": seats,
        "totalAmount": total_amount,
        "paymentMethod": payment_method,
        "status": "Confirmed"
    }
    db.Bookings.insert_one(booking_doc)
    return Response(clean_doc(booking_doc), status=status.HTTP_201_CREATED)

@csrf_exempt
@api_view(['GET', 'POST'])
def bookings_list(request):
    user = get_auth_user(request)
    if not user:
        return Response({"error": "Unauthorized"}, status=status.HTTP_401_UNAUTHORIZED)

    if request.method == 'GET':
        # If admin, fetch all bookings, otherwise only customer bookings
        if user.get('role') == 'admin':
            bookings = db.Bookings.find({})
        else:
            bookings = db.Bookings.find({"userId": user['_id']})
            
        detailed_bookings = []
        for b in bookings:
            show = db.Shows.find_one({"_id": b.get('showId')})
            movie = db.Movies.find_one({"_id": show.get('movieId')}) if show else None
            theatre = db.Theatres.find_one({"_id": show.get('theatreId')}) if show else None
            u = db.Users.find_one({"_id": b.get('userId')})
            
            booking_detail = dict(b)
            booking_detail['show'] = clean_doc(show)
            booking_detail['movie'] = clean_doc(movie)
            booking_detail['theatre'] = clean_doc(theatre)
            booking_detail['user'] = {
                "name": u.get('name') if u else "Guest",
                "email": u.get('email') if u else ""
            }
            detailed_bookings.append(booking_detail)
            
        return Response(clean_doc(detailed_bookings))

    elif request.method == 'POST':
        # Alias for book_seats
        return book_seats(request)

@csrf_exempt
@api_view(['GET', 'PUT', 'DELETE'])
def booking_detail(request, booking_id):
    user = get_auth_user(request)
    if not user:
        return Response({"error": "Unauthorized"}, status=status.HTTP_401_UNAUTHORIZED)

    booking = db.Bookings.find_one({"_id": booking_id})
    if not booking:
        return Response({"error": "Booking not found"}, status=status.HTTP_404_NOT_FOUND)

    # Permission check: admin or owner
    if user.get('role') != 'admin' and booking.get('userId') != user['_id']:
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    if request.method == 'GET':
        show = db.Shows.find_one({"_id": booking.get('showId')})
        movie = db.Movies.find_one({"_id": show.get('movieId')}) if show else None
        theatre = db.Theatres.find_one({"_id": show.get('theatreId')}) if show else None
        
        detail = dict(booking)
        detail['show'] = clean_doc(show)
        detail['movie'] = clean_doc(movie)
        detail['theatre'] = clean_doc(theatre)
        return Response(clean_doc(detail))

    elif request.method == 'PUT':
        # Update booking status (Admin or customer cancellation)
        data = request.data
        status_val = data.get('status', 'Confirmed')
        db.Bookings.update_one({"_id": booking_id}, {"$set": {"status": status_val}})
        updated = db.Bookings.find_one({"_id": booking_id})
        return Response(clean_doc(updated))

    elif request.method == 'DELETE':
        # Soft delete / Cancellation
        db.Bookings.update_one({"_id": booking_id}, {"$set": {"status": "Cancelled"}})
        return Response({"message": "Booking cancelled successfully"})

# ==========================================
# User Directory Management APIs
# ==========================================

@csrf_exempt
@api_view(['GET'])
def users_list(request):
    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    users = db.Users.find({})
    return Response(clean_doc(users))

@csrf_exempt
@api_view(['DELETE'])
def user_detail(request, user_id):
    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
    db.Users.delete_one({"_id": user_id})
    return Response({"message": "User deleted successfully"})

# ==========================================
# Dashboard APIs
# ==========================================

@csrf_exempt
@api_view(['GET'])
def dashboard_stats(request):
    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    total_movies = db.Movies.count_documents({})
    total_theatres = db.Theatres.count_documents({})
    total_screens = db.Screens.count_documents({})
    total_shows = db.Shows.count_documents({})
    total_bookings = db.Bookings.count_documents({})
    total_users = db.Users.count_documents({})

    # Calculate revenue
    bookings = db.Bookings.find({"status": "Confirmed"})
    total_revenue = sum(float(b.get('totalAmount', 0)) for b in bookings)
    
    # Simple Mock Revenue for Today and Month based on shows or hardcoded stats
    today_revenue = total_revenue * 0.4  # Mock breakdown
    monthly_revenue = total_revenue

    return Response({
        "totalMovies": total_movies,
        "totalTheatres": total_theatres,
        "totalScreens": total_screens,
        "totalShows": total_shows,
        "totalBookings": total_bookings,
        "totalUsers": total_users,
        "todayRevenue": today_revenue,
        "monthlyRevenue": monthly_revenue
    })

@csrf_exempt
@api_view(['GET'])
def dashboard_revenue(request):
    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    # Return daily revenue breakdown
    bookings = db.Bookings.find({"status": "Confirmed"})
    revenue_map = {}
    for b in bookings:
        # Resolve show date
        show = db.Shows.find_one({"_id": b.get('showId')})
        date_str = show.get('showDate', '2026-07-15') if show else '2026-07-15'
        revenue_map[date_str] = revenue_map.get(date_str, 0.0) + float(b.get('totalAmount', 0))

    revenue_data = [{"date": k, "revenue": v} for k, v in revenue_map.items()]
    return Response(revenue_data)

@csrf_exempt
@api_view(['GET'])
def dashboard_bookings(request):
    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    bookings = db.Bookings.find({})
    detailed = []
    for b in bookings:
        u = db.Users.find_one({"_id": b.get('userId')})
        show = db.Shows.find_one({"_id": b.get('showId')})
        movie = db.Movies.find_one({"_id": show.get('movieId')}) if show else None
        
        detailed.append({
            "_id": b['_id'],
            "userName": u.get('name') if u else "Guest",
            "movieTitle": movie.get('title') if movie else "Unknown",
            "amount": b.get('totalAmount', 0),
            "seats": b.get('seats', []),
            "status": b.get('status', 'Confirmed')
        })
    return Response(detailed)

@csrf_exempt
@api_view(['GET'])
def dashboard_top_movies(request):
    user = get_auth_user(request)
    if not user or user.get('role') != 'admin':
        return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    # Group bookings by Movie
    bookings = db.Bookings.find({"status": "Confirmed"})
    movie_sales = {}
    for b in bookings:
        show = db.Shows.find_one({"_id": b.get('showId')})
        if show:
            movie_id = show.get('movieId')
            movie_sales[movie_id] = movie_sales.get(movie_id, 0.0) + float(b.get('totalAmount', 0))

    top_movies = []
    for m_id, revenue in movie_sales.items():
        movie = db.Movies.find_one({"_id": m_id})
        if movie:
            top_movies.append({
                "movieId": m_id,
                "title": movie.get('title'),
                "revenue": revenue,
                "genre": movie.get('genre')
            })
    
    top_movies.sort(key=lambda x: x['revenue'], reverse=True)
    return Response(top_movies)

@csrf_exempt
@api_view(['GET', 'POST'])
def movie_reviews(request, movie_id):
    movie = db.Movies.find_one({"_id": movie_id})
    if not movie:
        return Response({"error": "Movie not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        reviews = db.Reviews.find({"movieId": movie_id})
        try:
            reviews.sort(key=lambda x: x.get('createdAt', ''), reverse=True)
        except Exception:
            pass
        return Response(clean_doc(reviews))

    elif request.method == 'POST':
        user = get_auth_user(request)
        if not user:
            return Response({"error": "Unauthorized. Please log in to post reviews."}, status=status.HTTP_401_UNAUTHORIZED)

        data = request.data
        try:
            rating = float(data.get('rating', 10.0))
        except ValueError:
            return Response({"error": "Invalid rating value"}, status=status.HTTP_400_BAD_REQUEST)

        comment = data.get('comment', '').strip()
        if not comment:
            return Response({"error": "Comment is required"}, status=status.HTTP_400_BAD_REQUEST)

        existing = db.Reviews.find_one({"movieId": movie_id, "userId": user['_id']})
        timestamp = datetime.datetime.now().isoformat()

        if existing:
            db.Reviews.update_one({"_id": existing['_id']}, {
                "$set": {
                    "rating": rating,
                    "comment": comment,
                    "createdAt": timestamp
                }
            })
            message = "Review updated successfully"
        else:
            review_doc = {
                "_id": str(uuid.uuid4()),
                "movieId": movie_id,
                "userId": user['_id'],
                "userName": user['name'],
                "rating": rating,
                "comment": comment,
                "createdAt": timestamp
            }
            db.Reviews.insert_one(review_doc)
            message = "Review submitted successfully"

        # Recalculate movie average rating
        all_reviews = db.Reviews.find({"movieId": movie_id})
        if all_reviews:
            avg_rating = sum(float(r.get('rating', 10.0)) for r in all_reviews) / len(all_reviews)
            db.Movies.update_one({"_id": movie_id}, {"$set": {"rating": f"{avg_rating:.1f}"}})

        return Response({"message": message})
