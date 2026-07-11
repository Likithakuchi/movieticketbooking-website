// CineVerse App - Core Frontend JavaScript

// Global state
let currentUser = null;
let currentToken = null;
let selectedSeats = [];
let currentShowPrice = 0;
let currentShowId = null;
let selectedCity = localStorage.getItem('selectedCity') || 'All';

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    loadSession();
    setupEventListeners();
    setupRouting();
    
    // Default redirect to home if no hash
    if (!window.location.hash) {
        window.location.hash = '#home';
    } else {
        routePage();
    }
});

// Load session from LocalStorage
function loadSession() {
    const token = localStorage.getItem('token');
    const userStr = localStorage.getItem('user');
    if (token && userStr) {
        currentToken = token;
        currentUser = JSON.parse(userStr);
    }
    updateNavbar();
}

// Save session
function saveSession(token, user) {
    currentToken = token;
    currentUser = user;
    localStorage.setItem('token', token);
    localStorage.setItem('user', JSON.stringify(user));
    updateNavbar();
}

// Clear session
function clearSession() {
    currentToken = null;
    currentUser = null;
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    updateNavbar();
    showToast('Logged out successfully', 'success');
    window.location.hash = '#home';
}

// Intercept fetch calls to inject Bearer token
async function apiFetch(url, options = {}) {
    options.headers = options.headers || {};
    if (currentToken) {
        options.headers['Authorization'] = `Bearer ${currentToken}`;
    }
    if (!(options.body instanceof FormData) && typeof options.body === 'object') {
        options.headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(options.body);
    }
    
    try {
        const response = await fetch(url, options);
        if (response.status === 401) {
            // Unauthorized - clear token and redirect
            clearSession();
            window.location.hash = '#login';
            throw new Error('Session expired. Please log in.');
        }
        if (!response.ok) {
            const errData = await response.json().catch(() => ({}));
            throw new Error(errData.error || `HTTP error! status: ${response.status}`);
        }
        return await response.json();
    } catch (error) {
        console.error('API Fetch Error:', error);
        throw error;
    }
}

// Show Toast messages
function showToast(message, type = 'primary') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    let iconClass = 'fa-circle-info';
    if (type === 'success') iconClass = 'fa-circle-check';
    if (type === 'danger') iconClass = 'fa-triangle-exclamation';
    
    toast.innerHTML = `<i class="fa-solid ${iconClass}"></i> <span>${message}</span>`;
    container.appendChild(toast);
    
    // Auto remove
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse forwards';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Dynamic Navbar render based on User role
function updateNavbar() {
    const authActions = document.getElementById('auth-header-actions');
    const navBookings = document.getElementById('nav-bookings');
    const navAdmin = document.getElementById('nav-admin');
    
    // Clear dynamic roles
    document.querySelectorAll('.customer-only, .admin-only').forEach(el => el.style.display = 'none');
    
    if (currentUser) {
        authActions.innerHTML = `
            <div class="user-profile-menu">
                <span class="user-greeting"><i class="fa-solid fa-circle-user"></i> Hello, <strong>${currentUser.name}</strong></span>
                <a href="#profile" class="btn btn-sm btn-secondary"><i class="fa-solid fa-user-gear"></i> Settings</a>
                <button class="btn btn-sm btn-danger" id="logout-btn"><i class="fa-solid fa-right-from-bracket"></i> Logout</button>
            </div>
        `;
        document.getElementById('logout-btn').addEventListener('click', () => {
            apiFetch('/api/logout', { method: 'POST' }).then(() => clearSession());
        });
        
        if (currentUser.role === 'admin') {
            document.querySelectorAll('.admin-only').forEach(el => el.style.display = 'flex');
        } else {
            document.querySelectorAll('.customer-only').forEach(el => el.style.display = 'flex');
        }
    } else {
        authActions.innerHTML = `
            <a href="#login" class="btn btn-secondary">Login</a>
            <a href="#register" class="btn btn-primary">Sign Up</a>
        `;
    }
}

// Setup static triggers
function setupEventListeners() {
    // Location selector handle
    const locSelect = document.getElementById('location-select');
    if (locSelect) {
        locSelect.value = selectedCity;
        locSelect.addEventListener('change', (e) => {
            selectedCity = e.target.value;
            localStorage.setItem('selectedCity', selectedCity);
            showToast(`City set to ${selectedCity}`, 'success');
            routePage();
        });
    }

    // Global search handle
    const searchInput = document.getElementById('global-search-input');
    searchInput.addEventListener('keyup', (e) => {
        const val = e.target.value;
        if (window.location.hash !== '#home') {
            window.location.hash = '#home';
        }
        filterMovies(val);
    });

    // Category pills click
    document.querySelectorAll('.filter-pills .pill').forEach(pill => {
        pill.addEventListener('click', (e) => {
            document.querySelectorAll('.filter-pills .pill').forEach(p => p.classList.remove('active'));
            e.target.classList.add('active');
            const path = e.target.getAttribute('data-filter');
            loadFilteredMovies(path);
        });
    });

    // Auth forms
    const loginForm = document.getElementById('login-form');
    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const email = document.getElementById('login-email').value;
            const password = document.getElementById('login-password').value;
            try {
                const res = await apiFetch('/api/login', {
                    method: 'POST',
                    body: { email, password }
                });
                saveSession(res.token, res.user);
                showToast(res.message, 'success');
                window.location.hash = localStorage.getItem('currentHash') || '#home';
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }

    const registerForm = document.getElementById('register-form');
    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const name = document.getElementById('register-name').value;
            const email = document.getElementById('register-email').value;
            const phone = document.getElementById('register-phone').value;
            const password = document.getElementById('register-password').value;
            const role = document.getElementById('register-role').value;
            
            try {
                const res = await apiFetch('/api/register', {
                    method: 'POST',
                    body: { name, email, phone, password, role }
                });
                saveSession(res.token, res.user);
                showToast(res.message, 'success');
                window.location.hash = localStorage.getItem('currentHash') || '#home';
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }

    // Profile form update
    const profileForm = document.getElementById('profile-form');
    if (profileForm) {
        profileForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const name = document.getElementById('profile-name').value;
            const phone = document.getElementById('profile-phone').value;
            const password = document.getElementById('profile-password').value;
            
            const payload = { name, phone };
            if (password) payload.password = password;
            
            try {
                const updated = await apiFetch('/api/profile', {
                    method: 'PUT',
                    body: payload
                });
                // Update local session info
                currentUser.name = updated.name;
                saveSession(currentToken, currentUser);
                showToast('Profile updated successfully!', 'success');
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }

    // Seat selector checkout click
    const confirmBookingBtn = document.getElementById('confirm-booking-btn');
    if (confirmBookingBtn) {
        confirmBookingBtn.addEventListener('click', async () => {
            if (selectedSeats.length === 0) {
                showToast('Please select at least one seat to proceed', 'danger');
                return;
            }
            
            const paymentMethod = document.querySelector('input[name="payment-method"]:checked').value;
            const totalAmount = parseFloat(document.getElementById('checkout-total-amount').innerText.replace('Rs. ', ''));
            
            try {
                await apiFetch('/api/seats/book', {
                    method: 'POST',
                    body: {
                        showId: currentShowId,
                        seats: selectedSeats,
                        paymentMethod,
                        totalAmount
                    }
                });
                showToast('Tickets booked successfully! Enjoy your movie.', 'success');
                window.location.hash = '#bookings';
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }

    // Admin Tabs Swapper
    document.querySelectorAll('.admin-tab').forEach(tab => {
        tab.addEventListener('click', (e) => {
            document.querySelectorAll('.admin-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.admin-content').forEach(c => c.classList.remove('active'));
            
            e.target.classList.add('active');
            const targetId = e.target.getAttribute('data-target');
            document.getElementById(targetId).classList.add('active');
            
            loadAdminTabContent(targetId);
        });
    });

    // Admin Create Movie
    const addMovieForm = document.getElementById('add-movie-form');
    if (addMovieForm) {
        addMovieForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const body = {
                title: document.getElementById('add-movie-title').value,
                genre: document.getElementById('add-movie-genre').value,
                language: document.getElementById('add-movie-language').value,
                duration: document.getElementById('add-movie-duration').value || '2h',
                rating: document.getElementById('add-movie-rating').value || '5.0',
                releaseDate: document.getElementById('add-movie-release').value,
                poster: document.getElementById('add-movie-poster').value,
                banner: document.getElementById('add-movie-banner').value,
                trailer: document.getElementById('add-movie-trailer').value,
                description: document.getElementById('add-movie-desc').value
            };
            
            try {
                await apiFetch('/api/movies', { method: 'POST', body });
                showToast('Movie listed successfully', 'success');
                document.getElementById('modal-add-movie').style.display = 'none';
                addMovieForm.reset();
                loadAdminTabContent('admin-tab-movies');
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }

    // Admin Create Theatre
    const addTheatreForm = document.getElementById('add-theatre-form');
    if (addTheatreForm) {
        addTheatreForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const body = {
                theatreName: document.getElementById('add-theatre-name').value,
                city: document.getElementById('add-theatre-city').value,
                address: document.getElementById('add-theatre-address').value,
                screens: parseInt(document.getElementById('add-theatre-screens').value || '1')
            };
            
            try {
                await apiFetch('/api/theatres', { method: 'POST', body });
                showToast('Theatre registered successfully', 'success');
                document.getElementById('modal-add-theatre').style.display = 'none';
                addTheatreForm.reset();
                loadAdminTabContent('admin-tab-theatres');
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }

    // Admin Create Show Setup
    const btnOpenAddShow = document.getElementById('btn-open-add-show-modal');
    if (btnOpenAddShow) {
        btnOpenAddShow.addEventListener('click', async () => {
            // Load dropdown lists
            try {
                const movies = await apiFetch('/api/movies');
                const theatres = await apiFetch('/api/theatres');
                
                const movieSelect = document.getElementById('add-show-movie');
                const theatreSelect = document.getElementById('add-show-theatre');
                const screenSelect = document.getElementById('add-show-screen');
                
                movieSelect.innerHTML = movies.map(m => `<option value="${m._id}">${m.title} (${m.language})</option>`).join('');
                theatreSelect.innerHTML = theatres.map(t => `<option value="${t._id}">${t.theatreName} (${t.city})</option>`).join('');
                
                // Function to update screen options when theatre changes
                const updateScreens = async () => {
                    const tId = theatreSelect.value;
                    if (tId) {
                        const screens = await apiFetch(`/api/screens?theatreId=${tId}`);
                        screenSelect.innerHTML = screens.map(s => `<option value="${s._id}">${s.screenName} (${s.totalSeats} seats)</option>`).join('');
                    }
                };
                
                theatreSelect.addEventListener('change', updateScreens);
                await updateScreens(); // initial load
                
                document.getElementById('modal-add-show').style.display = 'flex';
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }

    // Admin Create Show Submit
    const addShowForm = document.getElementById('add-show-form');
    if (addShowForm) {
        addShowForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const body = {
                movieId: document.getElementById('add-show-movie').value,
                theatreId: document.getElementById('add-show-theatre').value,
                screenId: document.getElementById('add-show-screen').value,
                showDate: document.getElementById('add-show-date').value,
                showTime: document.getElementById('add-show-time').value,
                ticketPrice: parseFloat(document.getElementById('add-show-price').value || '150')
            };
            
            try {
                await apiFetch('/api/shows', { method: 'POST', body });
                showToast('Show scheduled successfully', 'success');
                document.getElementById('modal-add-show').style.display = 'none';
                addShowForm.reset();
                loadAdminTabContent('admin-tab-shows');
            } catch (err) {
                showToast(err.message, 'danger');
            }
        });
    }
}

// Router Event Listeners
function setupRouting() {
    window.addEventListener('hashchange', routePage);
}

// Route navigation
function routePage() {
    const hash = window.location.hash || '#home';
    
    // Save last page for post-auth redirect if not login/register
    if (hash !== '#login' && hash !== '#register') {
        localStorage.setItem('currentHash', hash);
    }
    
    // De-activate all routes
    document.querySelectorAll('.spa-page').forEach(page => page.classList.remove('active'));
    document.querySelectorAll('.nav-links a').forEach(nav => nav.classList.remove('active'));
    
    // Matches dynamic parameters
    if (hash === '#home') {
        document.getElementById('page-home').classList.add('active');
        document.getElementById('nav-home').classList.add('active');
        loadHomePage();
    } else if (hash.startsWith('#movie/')) {
        document.getElementById('page-movie-detail').classList.add('active');
        const movieId = hash.split('/')[1];
        loadMovieDetails(movieId);
    } else if (hash.startsWith('#book/')) {
        // Authenticated check
        if (!currentUser) {
            showToast('Please login to book seats', 'danger');
            window.location.hash = '#login';
            return;
        }
        document.getElementById('page-book-seats').classList.add('active');
        const showId = hash.split('/')[1];
        loadBookingSeats(showId);
    } else if (hash === '#bookings') {
        if (!currentUser) {
            window.location.hash = '#login';
            return;
        }
        document.getElementById('page-bookings').classList.add('active');
        document.getElementById('nav-bookings').classList.add('active');
        loadBookingHistory();
    } else if (hash === '#profile') {
        if (!currentUser) {
            window.location.hash = '#login';
            return;
        }
        document.getElementById('page-profile').classList.add('active');
        loadUserProfile();
    } else if (hash === '#login') {
        document.getElementById('page-login').classList.add('active');
    } else if (hash === '#register') {
        document.getElementById('page-register').classList.add('active');
    } else if (hash === '#admin-dashboard') {
        if (!currentUser || currentUser.role !== 'admin') {
            showToast('Forbidden access', 'danger');
            window.location.hash = '#home';
            return;
        }
        document.getElementById('page-admin-dashboard').classList.add('active');
        document.getElementById('nav-admin').classList.add('active');
        
        // Trigger first sub-tab
        const activeSubTabId = document.querySelector('.admin-tab.active').getAttribute('data-target');
        loadAdminTabContent(activeSubTabId);
    }
    
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ==========================================
// Controllers & Page Loaders
// ==========================================

// Global Cache for Real-Time filter
let allMoviesCache = [];

async function loadHomePage() {
    const grid = document.getElementById('movies-grid-container');
    const trendingGrid = document.getElementById('trending-grid-container');
    grid.innerHTML = `<div class="loading"><i class="fa-solid fa-spinner fa-spin"></i> Loading movies...</div>`;
    if (trendingGrid) {
        trendingGrid.innerHTML = `<div class="loading"><i class="fa-solid fa-spinner fa-spin"></i> Loading trending...</div>`;
    }
    
    try {
        const fetchUrl = selectedCity === 'All' ? '/api/movies' : `/api/movies?city=${encodeURIComponent(selectedCity)}`;
        const movies = await apiFetch(fetchUrl);
        allMoviesCache = movies;
        renderMovies(movies);
        
        // Render trending section
        const trendingMovies = movies.filter(m => m.trending);
        renderTrendingMovies(trendingMovies);
        
        // Setup slider dynamic content if banners present
        const heroContainer = document.getElementById('hero-slider-container');
        const dotsContainer = document.getElementById('slider-dots-container');
        
        if (movies.length > 0) {
            // Select up to 3 movies for slider
            const sliderMovies = movies.slice(0, 3);
            
            heroContainer.innerHTML = sliderMovies.map((m, idx) => `
                <div class="hero-slide ${idx === 0 ? 'active' : ''}" style="background-image: linear-gradient(to top, var(--bg-primary), transparent), url('${m.banner || 'https://images.unsplash.com/photo-1536440136628-849c177e76a1?w=1200'}');">
                    <div class="slide-content">
                        <span class="slide-badge">Now Showing</span>
                        <h1 class="slide-title">${m.title}</h1>
                        <p class="slide-meta"><span class="rating"><i class="fa-solid fa-star text-gold"></i> ${m.rating}</span> &bull; ${m.language} &bull; ${m.duration} &bull; ${m.genre}</p>
                        <p class="slide-desc">${m.description || 'Experience the cinema magic on the big screen.'}</p>
                        <a href="#movie/${m._id}" class="btn btn-primary"><i class="fa-solid fa-play"></i> Get Tickets</a>
                    </div>
                </div>
            `).join('');
            
            dotsContainer.innerHTML = sliderMovies.map((_, idx) => `
                <span class="dot ${idx === 0 ? 'active' : ''}" data-idx="${idx}"></span>
            `).join('');
            
            // Slider click events
            document.querySelectorAll('.slider-dots .dot').forEach(dot => {
                dot.addEventListener('click', (e) => {
                    const idx = parseInt(e.target.getAttribute('data-idx'));
                    document.querySelectorAll('.hero-slide').forEach((slide, sIdx) => {
                        slide.classList.toggle('active', sIdx === idx);
                    });
                    document.querySelectorAll('.slider-dots .dot').forEach((d, dIdx) => {
                        d.classList.toggle('active', dIdx === idx);
                    });
                });
            });
        }
    } catch (err) {
        grid.innerHTML = `<div class="error"><i class="fa-solid fa-triangle-exclamation"></i> Failed to load movies: ${err.message}</div>`;
    }
}

// Render movie list
function renderMovies(movies) {
    const grid = document.getElementById('movies-grid-container');
    if (movies.length === 0) {
        grid.innerHTML = `<div class="empty-list">No movies found matching criteria.</div>`;
        return;
    }
    
    grid.innerHTML = movies.map(m => `
        <div class="movie-card" onclick="window.location.hash='#movie/${m._id}'">
            <div class="movie-poster-wrapper">
                <img src="${m.poster || 'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500'}" alt="${m.title}">
                <div class="movie-rating-badge"><i class="fa-solid fa-star text-gold"></i> ${m.rating}</div>
            </div>
            <div class="movie-card-info">
                <h3 class="movie-card-title">${m.title}</h3>
                <div class="movie-card-meta">
                    <span>${m.genre}</span>
                    <span>${m.language}</span>
                </div>
            </div>
        </div>
    `).join('');
}

// Render trending horizontal scroll
function renderTrendingMovies(movies) {
    const container = document.getElementById('trending-grid-container');
    if (!container) return;
    if (movies.length === 0) {
        container.innerHTML = `<div class="empty-list" style="grid-column: 1/-1;">No trending movies scheduled in ${selectedCity} right now.</div>`;
        return;
    }
    
    container.innerHTML = movies.map((m, idx) => `
        <div class="trending-movie-card" onclick="window.location.hash='#movie/${m._id}'">
            <div class="trending-poster-wrapper">
                <img src="${m.poster || 'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500'}" alt="${m.title}">
                <div class="trending-rank-badge">#${idx + 1}</div>
                <div class="trending-rating-badge"><i class="fa-solid fa-star text-gold"></i> ${m.rating}</div>
            </div>
            <div class="trending-movie-card-info">
                <h3 class="trending-movie-card-title">${m.title}</h3>
                <div class="trending-movie-card-meta">
                    <span>${m.genre}</span>
                    <span>${m.language}</span>
                </div>
            </div>
        </div>
    `).join('');
}

// Real-Time filter typing check
function filterMovies(query) {
    if (!query) {
        renderMovies(allMoviesCache);
        return;
    }
    const q = query.toLowerCase();
    const filtered = allMoviesCache.filter(m => 
        m.title.toLowerCase().includes(q) ||
        m.genre.toLowerCase().includes(q) ||
        m.language.toLowerCase().includes(q)
    );
    renderMovies(filtered);
}

// Fetch by Category Pill paths
async function loadFilteredMovies(filterPath) {
    const grid = document.getElementById('movies-grid-container');
    grid.innerHTML = `<div class="loading"><i class="fa-solid fa-spinner fa-spin"></i> Filtering movies...</div>`;
    
    try {
        let url = '/api/movies';
        if (filterPath !== 'all') {
            url = `/api/movies/${filterPath}`;
        }
        const movies = await apiFetch(url);
        renderMovies(movies);
    } catch (err) {
        grid.innerHTML = `<div class="error">Failed to filter movies: ${err.message}</div>`;
    }
}

// Movie details Page
async function loadMovieDetails(movieId) {
    const container = document.getElementById('show-schedule-container');
    container.innerHTML = `<div class="loading"><i class="fa-solid fa-spinner fa-spin"></i> Loading schedule...</div>`;
    
    try {
        const m = await apiFetch(`/api/movies/${movieId}`);
        
        // Render details
        document.getElementById('movie-detail-banner-bg').style.backgroundImage = `linear-gradient(to bottom, transparent 30%, var(--bg-primary)), url('${m.banner || 'https://images.unsplash.com/photo-1536440136628-849c177e76a1?w=1200'}')`;
        document.getElementById('movie-detail-poster').src = m.poster || 'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500';
        document.getElementById('movie-detail-title').innerText = m.title;
        document.getElementById('movie-detail-rating').innerText = m.rating;
        document.getElementById('movie-detail-genre').innerText = m.genre;
        document.getElementById('movie-detail-language').innerText = m.language;
        document.getElementById('movie-detail-duration').innerText = m.duration;
        document.getElementById('movie-detail-description').innerText = m.description || 'No summary available.';
        
        // Trailer button trigger
        const trailerBtn = document.getElementById('movie-detail-trailer-btn');
        if (m.trailer) {
            trailerBtn.style.display = 'flex';
            trailerBtn.onclick = () => {
                document.getElementById('trailer-video-frame').src = m.trailer;
                document.getElementById('modal-trailer-player').style.display = 'flex';
            };
        } else {
            trailerBtn.style.display = 'none';
        }

        // Fetch and load reviews
        loadMovieReviews(movieId);

        // Fetch Shows grouped by Theatre
        const shows = await apiFetch(`/api/shows/movie/${movieId}`);
        
        // Filter shows by selected location
        const filteredShows = selectedCity === 'All' 
            ? shows 
            : shows.filter(sh => sh.theatre && sh.theatre.city.toLowerCase() === selectedCity.toLowerCase());
            
        if (filteredShows.length === 0) {
            container.innerHTML = `<div class="empty-list">No upcoming shows scheduled for this movie in ${selectedCity}.</div>`;
            return;
        }

        // Grouping shows by theatreName
        const grouped = {};
        filteredShows.forEach(sh => {
            const tName = sh.theatre.theatreName;
            if (!grouped[tName]) {
                grouped[tName] = {
                    theatre: sh.theatre,
                    shows: []
                };
            }
            grouped[tName].shows.push(sh);
        });

        container.innerHTML = Object.values(grouped).map(group => `
            <div class="theatre-schedule-card">
                <div class="theatre-info-row" style="display: flex; align-items: center; gap: 15px;">
                    <img src="${group.theatre.image || 'https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=150&auto=format&fit=crop&q=60'}" 
                         style="width: 50px; height: 50px; object-fit: cover; border-radius: var(--border-radius-sm); border: 1px solid var(--border-glass);" 
                         alt="Cinema Photo">
                    <div>
                        <div class="theatre-name">${group.theatre.theatreName}</div>
                        <div class="theatre-location"><i class="fa-solid fa-location-dot text-red"></i> ${group.theatre.city} &bull; ${group.theatre.address}</div>
                    </div>
                </div>
                <div class="showtimes-grid">
                    ${group.shows.map(sh => `
                        <button class="showtime-pill" onclick="window.location.hash='#book/${sh._id}'">
                            <div><strong>${sh.showTime}</strong></div>
                            <div style="font-size: 11px; margin-top:2px; opacity:0.7;">${sh.screen.screenName} &bull; Rs. ${sh.ticketPrice}</div>
                        </button>
                    `).join('')}
                </div>
            </div>
        `).join('');

    } catch (err) {
        container.innerHTML = `<div class="error">Failed to load details: ${err.message}</div>`;
    }
}

// Seat booking layout
async function loadBookingSeats(showId) {
    selectedSeats = [];
    currentShowId = showId;
    
    const gridLayout = document.getElementById('seats-grid-layout');
    gridLayout.innerHTML = `<div class="loading"><i class="fa-solid fa-spinner fa-spin"></i> Arranging seats...</div>`;
    
    try {
        const show = await apiFetch(`/api/shows/${showId}`);
        const seatsData = await apiFetch(`/api/seats/${showId}`);
        
        currentShowPrice = show.ticketPrice;
        
        // Show info
        document.getElementById('booking-movie-title').innerText = show.movie.title;
        document.getElementById('booking-show-details').innerText = `${show.theatre.theatreName} | ${show.screen.screenName} | ${show.showDate} | ${show.showTime}`;
        
        // Render 120 seats: Row A to J (10 rows), column 1 to 12
        const rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J'];
        const cols = 12;
        
        let seatsHTML = '';
        for (let r of rows) {
            for (let c = 1; c <= cols; c++) {
                const seatCode = `${r}${c}`;
                const isBooked = seatsData.bookedSeats.includes(seatCode);
                
                seatsHTML += `
                    <div class="seat ${isBooked ? 'booked' : 'available'}" data-seat="${seatCode}">
                        ${seatCode}
                    </div>
                `;
            }
        }
        
        gridLayout.innerHTML = seatsHTML;
        setupSeatsInteraction();
        updateCheckoutSummary();

    } catch (err) {
        gridLayout.innerHTML = `<div class="error">Failed to arrange seating: ${err.message}</div>`;
    }
}

// Grid Seat Click listener
function setupSeatsInteraction() {
    document.querySelectorAll('.seats-interactive-grid .seat.available').forEach(seat => {
        seat.addEventListener('click', (e) => {
            const code = e.target.getAttribute('data-seat');
            
            if (e.target.classList.contains('selected')) {
                e.target.classList.remove('selected');
                selectedSeats = selectedSeats.filter(s => s !== code);
            } else {
                e.target.classList.add('selected');
                selectedSeats.push(code);
            }
            updateCheckoutSummary();
        });
    });
}

// Update totals widget
function updateCheckoutSummary() {
    const seatsLabel = document.getElementById('checkout-selected-seats');
    const baseLabel = document.getElementById('checkout-base-price');
    const feeLabel = document.getElementById('checkout-fees');
    const totalLabel = document.getElementById('checkout-total-amount');
    
    if (selectedSeats.length === 0) {
        seatsLabel.innerText = 'None';
        baseLabel.innerText = 'Rs. 0.00';
        feeLabel.innerText = 'Rs. 0.00';
        totalLabel.innerText = 'Rs. 0.00';
        return;
    }
    
    const base = selectedSeats.length * currentShowPrice;
    const fee = base * 0.1; // 10% fee
    const total = base + fee;
    
    seatsLabel.innerText = selectedSeats.join(', ');
    baseLabel.innerText = `Rs. ${base.toFixed(2)}`;
    feeLabel.innerText = `Rs. ${fee.toFixed(2)}`;
    totalLabel.innerText = `Rs. ${total.toFixed(2)}`;
}

// Customer Ticket History
async function loadBookingHistory() {
    const list = document.getElementById('bookings-history-list');
    list.innerHTML = `<div class="loading"><i class="fa-solid fa-spinner fa-spin"></i> Retrieving tickets...</div>`;
    
    try {
        const bookings = await apiFetch('/api/bookings');
        if (bookings.length === 0) {
            list.innerHTML = `<div class="empty-list">You haven't booked any movies yet. Explore now!</div>`;
            return;
        }

        list.innerHTML = bookings.map(b => {
            const isConfirmed = b.status === 'Confirmed';
            return `
                <div class="ticket-card">
                    <div class="ticket-decor-left"></div>
                    <div class="ticket-body-grid">
                        <div class="ticket-main">
                            <img src="${b.movie.poster || 'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500'}" class="ticket-poster" alt="Poster">
                            <div class="ticket-info">
                                <div>
                                    <h3 class="ticket-movie-title">${b.movie.title}</h3>
                                    <div class="ticket-meta-line"><i class="fa-solid fa-building-user text-red"></i> <strong>${b.theatre.theatreName}</strong></div>
                                    <div class="ticket-meta-line"><i class="fa-solid fa-calendar-day text-blue"></i> ${b.show ? b.show.showDate : ''} &bull; ${b.show ? b.show.showTime : ''} &bull; ${b.show ? b.show.screenId : ''}</div>
                                </div>
                                <div class="ticket-seats-box">
                                    <span class="ticket-badge">Seats: ${b.seats.join(', ')}</span>
                                    <span class="ticket-badge" style="margin-left: 8px;">Paid: Rs. ${b.totalAmount}</span>
                                </div>
                            </div>
                        </div>
                        <div class="ticket-bar-section">
                            <div class="ticket-status-label ${isConfirmed ? 'status-confirmed' : 'status-cancelled'}">
                                ${b.status}
                            </div>
                            <div class="ticket-barcode"></div>
                            ${isConfirmed ? `
                                <button class="btn btn-sm btn-danger" onclick="cancelTicket('${b._id}')">
                                    <i class="fa-solid fa-xmark"></i> Cancel Booking
                                </button>
                            ` : ''}
                        </div>
                    </div>
                </div>
            `;
        }).join('');

    } catch (err) {
        list.innerHTML = `<div class="error">Failed to load booking history: ${err.message}</div>`;
    }
}

// Cancel Booking trigger
async function cancelTicket(bookingId) {
    if (!confirm('Are you sure you want to cancel this booking? Seats will be released.')) return;
    
    try {
        await apiFetch(`/api/bookings/${bookingId}`, {
            method: 'DELETE'
        });
        showToast('Booking cancelled successfully', 'success');
        loadBookingHistory();
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

// Load user details
function loadUserProfile() {
    if (currentUser) {
        document.getElementById('profile-card-name').innerText = currentUser.name;
        document.getElementById('profile-card-email').innerText = currentUser.email;
        
        document.getElementById('profile-name').value = currentUser.name;
        document.getElementById('profile-phone').value = currentUser.phone || '';
        document.getElementById('profile-password').value = '';
    }
}

// ==========================================
// Admin Panels & Controllers
// ==========================================

function loadAdminTabContent(tabId) {
    if (tabId === 'admin-tab-stats') {
        loadAdminStats();
    } else if (tabId === 'admin-tab-movies') {
        loadAdminMovies();
    } else if (tabId === 'admin-tab-theatres') {
        loadAdminTheatres();
    } else if (tabId === 'admin-tab-shows') {
        loadAdminShows();
    } else if (tabId === 'admin-tab-bookings') {
        loadAdminBookings();
    } else if (tabId === 'admin-tab-users') {
        loadAdminUsers();
    }
}

// Overview stats
async function loadAdminStats() {
    try {
        const stats = await apiFetch('/api/dashboard');
        
        document.getElementById('kpi-movies').innerText = stats.totalMovies;
        document.getElementById('kpi-theatres').innerText = stats.totalTheatres;
        document.getElementById('kpi-bookings').innerText = stats.totalBookings;
        document.getElementById('kpi-users').innerText = stats.totalUsers;
        document.getElementById('kpi-revenue').innerText = `Rs. ${stats.monthlyRevenue.toFixed(2)}`;
        
        // Load trends
        const revenueTrends = await apiFetch('/api/dashboard/revenue');
        const trendsList = document.getElementById('revenue-dates-list');
        
        if (revenueTrends.length === 0) {
            trendsList.innerHTML = `<div style="font-size:13px; color:var(--text-secondary);">No sales records.</div>`;
        } else {
            // Find max revenue for bar scaling
            const maxRev = Math.max(...revenueTrends.map(t => t.revenue), 1);
            trendsList.innerHTML = revenueTrends.map(t => {
                const percentage = (t.revenue / maxRev) * 100;
                return `
                    <div class="revenue-bar-row">
                        <div class="revenue-bar-label">${t.date}</div>
                        <div class="revenue-bar-wrapper">
                            <div class="revenue-bar-fill" style="width: ${percentage}%"></div>
                        </div>
                        <div style="font-weight: 700;">Rs. ${t.revenue}</div>
                    </div>
                `;
            }).join('');
        }

        // Load Top performing movies ranking
        const topMovies = await apiFetch('/api/dashboard/top-movies');
        const topContainer = document.getElementById('top-movies-container');
        if (topMovies.length === 0) {
            topContainer.innerHTML = `<div style="font-size:13px; color:var(--text-secondary);">No performing statistics.</div>`;
        } else {
            topContainer.innerHTML = topMovies.slice(0, 5).map((m, idx) => `
                <div class="top-movie-item">
                    <span><strong>#${idx + 1}</strong> &bull; ${m.title} <span style="opacity:0.6; font-size:11px;">(${m.genre})</span></span>
                    <strong>Rs. ${m.revenue}</strong>
                </div>
            `).join('');
        }

    } catch (err) {
        showToast(err.message, 'danger');
    }
}

// Admin movies CRUD table
async function loadAdminMovies() {
    const tableBody = document.getElementById('admin-movies-table-body');
    tableBody.innerHTML = `<tr><td colspan="7">Loading inventory...</td></tr>`;
    
    try {
        const movies = await apiFetch('/api/movies');
        tableBody.innerHTML = movies.map(m => `
            <tr>
                <td><img src="${m.poster || 'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=100'}" class="table-poster" alt="p"></td>
                <td><strong>${m.title}</strong></td>
                <td>${m.genre}</td>
                <td>${m.language}</td>
                <td>${m.duration}</td>
                <td><i class="fa-solid fa-star text-gold"></i> ${m.rating}</td>
                <td>
                    <button class="btn btn-sm btn-danger" onclick="deleteMovie('${m._id}')">
                        <i class="fa-solid fa-trash"></i> Delete
                    </button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

async function deleteMovie(id) {
    if (!confirm('Are you sure you want to delete this movie?')) return;
    try {
        await apiFetch(`/api/movies/${id}`, { method: 'DELETE' });
        showToast('Movie deleted successfully', 'success');
        loadAdminMovies();
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

// Admin Theatres CRUD table
async function loadAdminTheatres() {
    const tableBody = document.getElementById('admin-theatres-table-body');
    tableBody.innerHTML = `<tr><td colspan="5">Loading locations...</td></tr>`;
    
    try {
        const theatres = await apiFetch('/api/theatres');
        tableBody.innerHTML = theatres.map(t => `
            <tr>
                <td><strong>${t.theatreName}</strong></td>
                <td>${t.city}</td>
                <td>${t.address}</td>
                <td>${t.screens} Screens</td>
                <td>
                    <button class="btn btn-sm btn-danger" onclick="deleteTheatre('${t._id}')">
                        <i class="fa-solid fa-trash"></i> Delete
                    </button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

async function deleteTheatre(id) {
    if (!confirm('Are you sure you want to delete this theatre? Associated screens and shows will also be deleted.')) return;
    try {
        await apiFetch(`/api/theatres/${id}`, { method: 'DELETE' });
        showToast('Theatre deleted successfully', 'success');
        loadAdminTheatres();
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

// Admin Shows CRUD table
async function loadAdminShows() {
    const tableBody = document.getElementById('admin-shows-table-body');
    tableBody.innerHTML = `<tr><td colspan="7">Loading schedules...</td></tr>`;
    
    try {
        const shows = await apiFetch('/api/shows');
        tableBody.innerHTML = shows.map(sh => `
            <tr>
                <td><strong>${sh.movie ? sh.movie.title : 'Unknown'}</strong></td>
                <td>${sh.theatre ? sh.theatre.theatreName : 'Unknown'}</td>
                <td>${sh.screen ? sh.screen.screenName : 'Screen'}</td>
                <td>${sh.showDate}</td>
                <td>${sh.showTime}</td>
                <td>Rs. ${sh.ticketPrice}</td>
                <td>
                    <button class="btn btn-sm btn-danger" onclick="deleteShow('${sh._id}')">
                        <i class="fa-solid fa-trash"></i> Delete
                    </button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

async function deleteShow(id) {
    if (!confirm('Are you sure you want to cancel and delete this show?')) return;
    try {
        await apiFetch(`/api/shows/${id}`, { method: 'DELETE' });
        showToast('Show deleted successfully', 'success');
        loadAdminShows();
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

// Admin Bookings listing
async function loadAdminBookings() {
    const tableBody = document.getElementById('admin-bookings-table-body');
    tableBody.innerHTML = `<tr><td colspan="7">Loading bookings...</td></tr>`;
    
    try {
        const bookings = await apiFetch('/api/bookings');
        tableBody.innerHTML = bookings.map(b => {
            const isConfirmed = b.status === 'Confirmed';
            return `
                <tr>
                    <td><code>${b._id.slice(0, 8)}...</code></td>
                    <td><strong>${b.user ? b.user.name : 'Guest'}</strong><br><span style="opacity:0.6; font-size:11px;">${b.user ? b.user.email : ''}</span></td>
                    <td>${b.movie ? b.movie.title : 'Unknown'}</td>
                    <td><span class="ticket-badge">${b.seats.join(', ')}</span></td>
                    <td>Rs. ${b.totalAmount}</td>
                    <td class="${isConfirmed ? 'status-confirmed' : 'status-cancelled'}"><strong>${b.status}</strong></td>
                    <td>
                        ${isConfirmed ? `
                            <button class="btn btn-sm btn-danger" onclick="cancelAdminBooking('${b._id}')">
                                <i class="fa-solid fa-xmark"></i> Cancel
                            </button>
                        ` : '<span style="opacity:0.4;">None</span>'}
                    </td>
                </tr>
            `;
        }).join('');
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

async function cancelAdminBooking(bookingId) {
    if (!confirm('Cancel this customer booking? Refund will be simulated.')) return;
    try {
        await apiFetch(`/api/bookings/${bookingId}`, {
            method: 'PUT',
            body: { status: 'Cancelled' }
        });
        showToast('Booking cancelled by administrator', 'success');
        loadAdminBookings();
    } catch (err) {
        showToast(err.message, 'danger');
    }
}

// Admin Users management listing
async function loadAdminUsers() {
    const tableBody = document.getElementById('admin-users-table-body');
    tableBody.innerHTML = `<tr><td colspan="5">Loading users...</td></tr>`;
    
    try {
        // We can retrieve user list by sending a call to an admin profile list or similar.
        // Wait, does an endpoint exist? The prompt lists:
        // User Management -> View Users, Block User, Delete User
        // Let's check how to get the user list. We can implement a simple user retrieval in dashboard stats
        // or a custom route, but wait! We can fetch it by doing a GET call to /api/dashboard/users
        // Let's verify our views.py. Ah, did we write an endpoint for user list in views.py?
        // Let's check: we didn't add `/api/users` in urls.py!
        // Wait, let's see. In views.py, is there an user listing? No, but wait, we have `db.Users.find({})`.
        // Let's check: we should create an API view for `/api/users` and `/api/users/{id}` (DELETE/PUT) so the admin can manage users!
        // This is a small gap in views.py and urls.py! Let's edit both to add user CRUD views!
        // This is why we check tasks and plan. I will add the user listing REST API.
        // First, let's see: We can add:
        // GET /api/users -> List all users (admin only)
        // DELETE /api/users/{id} -> Delete user (admin only)
        // PUT /api/users/{id} -> Block user (or toggle role) (admin only)
        // Let's implement this endpoint quickly in urls.py and views.py!
        // Let's create a placeholder or load data from dashboard bookings for now. But adding a real user API is much better and complete!
        // Let's check how we can do it. In `views.py`, we can write:
        // `@api_view(['GET', 'POST'])` or just `users_list(request)`
        // Let's add `/api/users` and `/api/users/<str:user_id>` in `api/urls.py` and `api/views.py`.
        
        // Wait, for now let's write the fetch logic in app.js as if the endpoint is /api/users.
        const users = await apiFetch('/api/users');
        tableBody.innerHTML = users.map(u => `
            <tr>
                <td><strong>${u.name}</strong></td>
                <td><code>${u.email}</code></td>
                <td>${u.phone || 'N/A'}</td>
                <td><span class="ticket-badge" style="background-color: ${u.role === 'admin' ? 'var(--color-primary-glow)' : 'rgba(255,255,255,0.05)'};">${u.role.toUpperCase()}</span></td>
                <td>
                    ${u._id !== currentUser.id ? `
                        <button class="btn btn-sm btn-danger" onclick="deleteUser('${u._id}')">
                            <i class="fa-solid fa-user-slash"></i> Delete
                        </button>
                    ` : '<span style="opacity:0.4;">Active (You)</span>'}
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tableBody.innerHTML = `<tr><td colspan="5" style="color:var(--color-primary)">Failed to fetch user directory. Adding endpoint...</td></tr>`;
        showToast(err.message, 'danger');
    }
}

async function deleteUser(id) {
    if (!confirm('Are you sure you want to delete this user? All bookings may become detached.')) return;
    try {
        await apiFetch(`/api/users/${id}`, { method: 'DELETE' });
        showToast('User profile removed successfully', 'success');
        loadAdminUsers();
    } catch (err) {
        showToast(err.message, 'danger');
    }
}
window.deleteUser = deleteUser;
window.cancelAdminBooking = cancelAdminBooking;
window.deleteShow = deleteShow;
window.deleteTheatre = deleteTheatre;
window.deleteMovie = deleteMovie;
window.cancelTicket = cancelTicket;

// Movie Reviews Logic
let selectedReviewRating = 0;

async function loadMovieReviews(movieId) {
    const reviewsList = document.getElementById('movie-reviews-list');
    const formContainer = document.getElementById('movie-review-form-container');
    
    if (!reviewsList || !formContainer) return;
    
    reviewsList.innerHTML = `<div class="loading"><i class="fa-solid fa-spinner fa-spin"></i> Loading reviews...</div>`;
    
    // Render review submission form or login prompt
    if (currentUser) {
        formContainer.innerHTML = `
            <h4>Write a Review</h4>
            <form id="submit-review-form" class="review-form-body">
                <div style="display: flex; align-items: center; gap: 15px; margin-bottom: 12px;">
                    <span style="font-size: 14px; color: var(--text-secondary);">Your Rating:</span>
                    <div class="star-rating-selector" id="star-rating-selector">
                        ${Array.from({ length: 10 }, (_, i) => `
                            <button type="button" class="star-btn" data-value="${i + 1}"><i class="fa-regular fa-star"></i></button>
                        `).join('')}
                    </div>
                    <span class="review-rating-display" id="selected-rating-badge">Select Rating</span>
                </div>
                <textarea id="review-comment-textarea" placeholder="Share your detailed feedback on this movie..." required></textarea>
                <button type="submit" class="btn btn-primary"><i class="fa-solid fa-paper-plane"></i> Submit Review</button>
            </form>
        `;
        setupStarRatingSelector();
        setupReviewFormSubmission(movieId);
    } else {
        formContainer.innerHTML = `
            <div class="review-login-prompt">
                <p>Please log in to write a review and share your experience.</p>
                <a href="#login" class="btn btn-secondary btn-sm"><i class="fa-solid fa-right-from-bracket"></i> Login / Sign Up</a>
            </div>
        `;
    }
    
    try {
        const reviews = await apiFetch(`/api/movies/${movieId}/reviews`);
        
        if (reviews.length === 0) {
            reviewsList.innerHTML = `
                <div class="reviews-empty">
                    <i class="fa-regular fa-comments"></i>
                    <p>No reviews yet. Be the first one to rate and review this movie!</p>
                </div>
            `;
            return;
        }
        
        reviewsList.innerHTML = reviews.map(r => {
            const dateObj = new Date(r.createdAt);
            const dateStr = dateObj.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
            
            // User initials for avatar
            const initials = r.userName ? r.userName.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase() : 'U';
            
            return `
                <div class="review-card">
                    <div class="review-card-header">
                        <div class="review-user-info">
                            <div class="review-avatar">${initials}</div>
                            <div>
                                <div class="review-user-name">${r.userName}</div>
                                <div class="review-date">${dateStr}</div>
                            </div>
                        </div>
                        <div class="review-rating-badge">
                            <i class="fa-solid fa-star text-gold"></i>
                            <span>${r.rating}/10</span>
                        </div>
                    </div>
                    <p class="review-comment">${r.comment}</p>
                </div>
            `;
        }).join('');
    } catch (err) {
        reviewsList.innerHTML = `<div class="error">Failed to load reviews: ${err.message}</div>`;
    }
}

function setupStarRatingSelector() {
    selectedReviewRating = 0;
    const stars = document.querySelectorAll('#star-rating-selector .star-btn');
    const badge = document.getElementById('selected-rating-badge');
    
    stars.forEach(star => {
        star.addEventListener('mouseenter', (e) => {
            const hoverVal = parseInt(e.currentTarget.getAttribute('data-value'));
            highlightStars(hoverVal);
        });
        
        star.addEventListener('mouseleave', () => {
            highlightStars(selectedReviewRating);
        });
        
        star.addEventListener('click', (e) => {
            selectedReviewRating = parseInt(e.currentTarget.getAttribute('data-value'));
            highlightStars(selectedReviewRating);
            badge.innerText = `${selectedReviewRating} / 10`;
            badge.style.color = 'var(--color-gold)';
        });
    });
}

function highlightStars(val) {
    const stars = document.querySelectorAll('#star-rating-selector .star-btn');
    stars.forEach(star => {
        const starVal = parseInt(star.getAttribute('data-value'));
        const icon = star.querySelector('i');
        if (starVal <= val) {
            star.classList.add('active');
            icon.className = 'fa-solid fa-star';
        } else {
            star.classList.remove('active');
            icon.className = 'fa-regular fa-star';
        }
    });
}

function setupReviewFormSubmission(movieId) {
    const form = document.getElementById('submit-review-form');
    if (!form) return;
    
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        if (selectedReviewRating === 0) {
            showToast('Please select a rating from 1 to 10', 'danger');
            return;
        }
        
        const comment = document.getElementById('review-comment-textarea').value.trim();
        
        try {
            const res = await apiFetch(`/api/movies/${movieId}/reviews`, {
                method: 'POST',
                body: {
                    rating: selectedReviewRating,
                    comment: comment
                }
            });
            showToast(res.message, 'success');
            
            // Reload reviews list
            await loadMovieReviews(movieId);
            
            // Reload overall details to show updated rating
            const updatedMovie = await apiFetch(`/api/movies/${movieId}`);
            const ratingBadge = document.getElementById('movie-detail-rating');
            if (ratingBadge) ratingBadge.innerText = updatedMovie.rating;
            
            // Update cache
            const cachedIdx = allMoviesCache.findIndex(m => m._id === movieId);
            if (cachedIdx !== -1) {
                allMoviesCache[cachedIdx].rating = updatedMovie.rating;
            }
        } catch (err) {
            showToast(err.message, 'danger');
        }
    });
}

window.loadMovieReviews = loadMovieReviews;

