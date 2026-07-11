from django.urls import path
from . import views

urlpatterns = [
    # Authentication
    path('register', views.register, name='register'),
    path('login', views.login, name='login'),
    path('logout', views.logout_view, name='logout'),
    path('profile', views.profile, name='profile'),

    # Movies
    path('movies', views.movies_list, name='movies_list'),
    path('movies/search', views.movie_search, name='movie_search'),
    path('movies/<str:movie_id>', views.movie_detail, name='movie_detail'),
    path('movies/genre/<str:genre>', views.movies_by_genre, name='movies_by_genre'),
    path('movies/language/<str:language>', views.movies_by_language, name='movies_by_language'),

    # Theatres
    path('theatres', views.theatres_list, name='theatres_list'),
    path('theatres/<str:theatre_id>', views.theatre_detail, name='theatre_detail'),

    # Screens
    path('screens', views.screens_list, name='screens_list'),
    path('screens/<str:screen_id>', views.screen_detail, name='screen_detail'),

    # Shows
    path('shows', views.shows_list, name='shows_list'),
    path('shows/<str:show_id>', views.show_detail, name='show_detail'),
    path('shows/movie/<str:movie_id>', views.shows_by_movie, name='shows_by_movie'),
    path('shows/theatre/<str:theatre_id>', views.shows_by_theatre, name='shows_by_theatre'),

    # Seats
    path('seats/<str:show_id>', views.seats_list, name='seats_list'),
    path('seats/book', views.book_seats, name='book_seats'),

    # Bookings
    path('bookings', views.bookings_list, name='bookings_list'),
    path('bookings/<str:booking_id>', views.booking_detail, name='booking_detail'),

    # Users
    path('users', views.users_list, name='users_list'),
    path('users/<str:user_id>', views.user_detail, name='user_detail'),

    # Dashboard
    path('dashboard', views.dashboard_stats, name='dashboard_stats'),
    path('dashboard/revenue', views.dashboard_revenue, name='dashboard_revenue'),
    path('dashboard/bookings', views.dashboard_bookings, name='dashboard_bookings'),
    path('dashboard/top-movies', views.dashboard_top_movies, name='dashboard_top_movies'),
    path('movies/<str:movie_id>/reviews', views.movie_reviews, name='movie_reviews'),
]
