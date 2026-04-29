from flask import Flask, render_template, redirect, url_for, request, session, flash, jsonify
from functools import wraps
import os, hashlib, re
from datetime import datetime
from werkzeug.utils import secure_filename
from supabase import create_client, Client
import uuid
from dotenv import load_dotenv

load_dotenv()
if not os.environ.get("SUPABASE_URL") or not os.environ.get("SUPABASE_KEY"):
    print("Error: SUPABASE_URL and SUPABASE_KEY must be set in the environment variables.")
    exit(1) 
else:
    print("Supabase configuration loaded successfully.")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "realtor_secret_key_change_in_production")
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024

# Supabase configuration
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Storage bucket name
STORAGE_BUCKET = "realtor-uploads"

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif", "mp4"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def upload_to_supabase(file, prefix="img"):
    """Upload file to Supabase Storage and return public URL"""
    if file and file.filename and allowed_file(file.filename):
        ext = file.filename.rsplit(".", 1)[1].lower()
        # Generate unique filename
        unique_name = f"{prefix}_{uuid.uuid4().hex[:12]}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
        
        try:
            # Read file data
            file_data = file.read()
            
            # Upload to Supabase Storage
            result = supabase.storage.from_(STORAGE_BUCKET).upload(
                unique_name,
                file_data,
                {"content-type": file.content_type or f"image/{ext}"}
            )
            
            # Get public URL
            public_url = supabase.storage.from_(STORAGE_BUCKET).get_public_url(unique_name)
            return public_url
        except Exception as e:
            print(f"Upload error: {e}")
            return None
    return None

# ---------- helpers ----------

def get_realtor_profile():
    """Get realtor profile from Supabase"""
    result = supabase.table("realtor_profile").select("*").limit(1).execute()
    if result.data:
        return result.data[0]
    # Return default if not found
    return {
        "name": "Your Name",
        "title": "Real Estate Agent",
        "tagline": "Making Your Dreams Come Home",
        "bio": "Professional realtor with years of experience.",
        "phone": "(555) 123-4567",
        "email": "agent@example.com",
        "license": "DRE #12345678",
        "years": "10+",
        "sales": "200+",
        "volume": "$50M+",
        "photo": "",
        "hero_bg": ""
    }

def update_realtor_profile(data):
    """Update realtor profile in Supabase"""
    # Check if profile exists
    result = supabase.table("realtor_profile").select("id").limit(1).execute()
    
    if result.data:
        # Update existing
        supabase.table("realtor_profile").update(data).eq("id", result.data[0]["id"]).execute()
    else:
        # Insert new
        supabase.table("realtor_profile").insert(data).execute()

def get_admin_credentials():
    """Get admin credentials from Supabase"""
    result = supabase.table("admin_users").select("*").limit(1).execute()
    if result.data:
        return result.data[0]
    return {"username": "admin", "password": hash_pw("admin123")}

def get_listings():
    """Get all listings from Supabase"""
    result = supabase.table("listings").select("*").order("id", desc=True).execute()
    return result.data if result.data else []

def get_listing_by_id(listing_id):
    """Get single listing by ID"""
    result = supabase.table("listings").select("*").eq("id", listing_id).limit(1).execute()
    return result.data[0] if result.data else None

def get_testimonials():
    """Get all testimonials from Supabase"""
    result = supabase.table("testimonials").select("*").order("id", desc=True).execute()
    return result.data if result.data else []

def get_inquiries():
    """Get all inquiries from Supabase"""
    result = supabase.table("inquiries").select("*").order("id", desc=True).execute()
    return result.data if result.data else []

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# ---------- public routes ----------

@app.route("/")
def index():
    realtor = get_realtor_profile()
    listings = get_listings()
    active = [p for p in listings if p["status"] == "active"]
    sold = [p for p in listings if p["status"] == "sold"]
    testimonials = get_testimonials()
    
    return render_template("index.html", realtor=realtor,
                           listings=active, sold=sold,
                           testimonials=testimonials)

@app.route("/property/<int:pid>")
def property_detail(pid):
    realtor = get_realtor_profile()
    prop = get_listing_by_id(pid)
    if not prop:
        return redirect(url_for("index"))
    
    listings = get_listings()
    related = [p for p in listings if p["id"] != pid and p["status"] == "active"][:3]
    return render_template("property.html", property=prop, realtor=realtor, related=related)

@app.route("/listings")
def listings_page():
    realtor = get_realtor_profile()
    listings = get_listings()
    active = [p for p in listings if p["status"] == "active"]
    sold = [p for p in listings if p["status"] == "sold"]
    
    # Filter params
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")
    beds = request.args.get("beds", "")
    sort = request.args.get("sort", "newest")
    ptype = request.args.get("type", "all")

    def price_val(p_str):
        if not p_str: return 0
        digits = re.sub(r"[^0-9]", "", str(p_str))
        return int(digits) if digits else 0

    if beds:
        try: active = [p for p in active if int(p.get("beds", "0")) >= int(beds)]
        except: pass
    if min_price:
        try: active = [p for p in active if price_val(p.get("price", "0")) >= int(min_price)]
        except: pass
    if max_price:
        try: active = [p for p in active if price_val(p.get("price", "0")) <= int(max_price)]
        except: pass

    if sort == "price_asc":
        active.sort(key=lambda p: price_val(p.get("price", "0")))
    elif sort == "price_desc":
        active.sort(key=lambda p: price_val(p.get("price", "0")), reverse=True)

    return render_template("listings.html", realtor=realtor,
                           listings=active, sold=sold,
                           total=len(active), filters=request.args)

@app.route("/contact", methods=["POST"])
def contact():
    inquiry_data = {
        "name": request.form.get("name"),
        "email": request.form.get("email"),
        "phone": request.form.get("phone", ""),
        "message": request.form.get("message"),
        "date": datetime.now().strftime("%b %d, %Y")
    }
    
    supabase.table("inquiries").insert(inquiry_data).execute()
    flash("Thanks! We'll be in touch soon.", "success")
    return redirect(url_for("index") + "#contact")

# ---------- admin auth ----------

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        admin = get_admin_credentials()
        pw = hash_pw(request.form.get("password", ""))
        if request.form.get("username") == admin["username"] and pw == admin["password"]:
            session["admin"] = True
            return redirect(url_for("dashboard"))
        flash("Invalid credentials.", "error")
    return render_template("login.html")

@app.route("/admin/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("login"))

# ---------- admin dashboard ----------

@app.route("/admin")
@login_required
def dashboard():
    realtor = get_realtor_profile()
    listings = get_listings()
    active = [p for p in listings if p["status"] == "active"]
    sold = [p for p in listings if p["status"] == "sold"]
    testimonials = get_testimonials()
    inquiries = get_inquiries()
    
    return render_template("dashboard.html", realtor=realtor,
                           listings=listings, active=active,
                           sold=sold, testimonials=testimonials,
                           inquiries=inquiries)

# ---------- admin — realtor profile ----------

@app.route("/admin/profile", methods=["POST"])
@login_required
def update_profile():
    profile_data = {
        "name": request.form.get("name"),
        "title": request.form.get("title"),
        "tagline": request.form.get("tagline"),
        "bio": request.form.get("bio"),
        "phone": request.form.get("phone"),
        "email": request.form.get("email"),
        "license": request.form.get("license"),
        "years": request.form.get("years"),
        "sales": request.form.get("sales"),
        "volume": request.form.get("volume"),
    }
    
    # Handle hero background image
    hero_url = request.form.get("hero_bg_url", "").strip()
    hero_file = request.files.get("hero_bg_file")
    uploaded = upload_to_supabase(hero_file, "hero")
    if uploaded:
        profile_data["hero_bg"] = uploaded
    elif hero_url:
        profile_data["hero_bg"] = hero_url
    else:
        # Keep existing hero_bg
        current = get_realtor_profile()
        profile_data["hero_bg"] = current.get("hero_bg", "")

    # Handle realtor photo
    photo_url = request.form.get("photo_url", "").strip()
    photo_file = request.files.get("photo_file")
    uploaded_photo = upload_to_supabase(photo_file, "photo")
    if uploaded_photo:
        profile_data["photo"] = uploaded_photo
    elif photo_url:
        profile_data["photo"] = photo_url
    else:
        # Keep existing photo
        current = get_realtor_profile()
        profile_data["photo"] = current.get("photo", "")

    update_realtor_profile(profile_data)
    flash("Profile updated.", "success")
    return redirect(url_for("dashboard") + "#profile")

# ---------- admin — listings ----------

@app.route("/admin/listing/add", methods=["POST"])
@login_required
def add_listing():
    # Handle multiple photo uploads
    gallery = []
    for f_obj in request.files.getlist("gallery_files"):
        url = upload_to_supabase(f_obj, "listing")
        if url:
            gallery.append(url)
    
    # Also accept extra URL fields
    for url in request.form.getlist("gallery_url"):
        url = url.strip()
        if url:
            gallery.append(url)
    
    # Single image fallback
    single_file = request.files.get("image_file")
    single_uploaded = upload_to_supabase(single_file, "listing")
    single_url = single_uploaded or request.form.get("image", "").strip()
    if single_url and single_url not in gallery:
        gallery.insert(0, single_url)
    
    if not gallery:
        gallery = ["https://images.unsplash.com/photo-1570129477492-45c003edd2be?w=800&q=80"]
    
    listing_data = {
        "title": request.form.get("title"),
        "address": request.form.get("address"),
        "price": request.form.get("price"),
        "beds": request.form.get("beds"),
        "baths": request.form.get("baths"),
        "sqft": request.form.get("sqft"),
        "description": request.form.get("description"),
        "image": gallery[0],
        "gallery": gallery,
        "status": request.form.get("status", "active"),
        "date": datetime.now().strftime("%b %d, %Y"),
        "tour": {
            "enabled": False,
            "rooms": []
        }
    }
    
    supabase.table("listings").insert(listing_data).execute()
    flash("Listing added.", "success")
    return redirect(url_for("dashboard") + "#listings")

@app.route("/admin/listing/edit/<int:lid>", methods=["POST"])
@login_required
def edit_listing(lid):
    listing = get_listing_by_id(lid)
    if not listing:
        flash("Listing not found.", "error")
        return redirect(url_for("dashboard"))
    
    # Start from existing gallery, remove deleted ones
    keep = request.form.getlist("keep_photo")
    gallery = [u for u in listing.get("gallery", [listing.get("image", "")]) if u in keep]
    
    # Add newly uploaded files
    for f_obj in request.files.getlist("gallery_files"):
        url = upload_to_supabase(f_obj, "listing")
        if url:
            gallery.append(url)
    
    # Add new URLs
    for url in request.form.getlist("gallery_url"):
        url = url.strip()
        if url and url not in gallery:
            gallery.append(url)
    
    if not gallery:
        gallery = [listing.get("image", "https://images.unsplash.com/photo-1570129477492-45c003edd2be?w=800&q=80")]
    
    # Handle multi-room tour
    enable_tour = "enable_tour" in request.form
    
    # Start with existing rooms that should be kept
    keep_room_ids = request.form.getlist("keep_room_id")
    keep_room_ids = [int(rid) for rid in keep_room_ids if rid]
    existing_rooms = listing.get("tour", {}).get("rooms", [])
    rooms = [r for r in existing_rooms if r["id"] in keep_room_ids]
    
    # Update names of existing kept rooms
    for room in rooms:
        new_name = request.form.get(f"existing_room_name[{room['id']}]", "").strip()
        if new_name:
            room["name"] = new_name
    
    # Add newly uploaded rooms
    new_room_names = request.form.getlist("new_room_name[]")
    new_room_files = request.files.getlist("new_room_file[]")
    
    # Find max room ID for auto-incrementing
    max_id = max((r["id"] for r in rooms), default=0)
    
    for name, file_obj in zip(new_room_names, new_room_files):
        name = name.strip()
        if name and file_obj and allowed_file(file_obj.filename):
            url = upload_to_supabase(file_obj, "tour_panorama")
            if url:
                max_id += 1
                rooms.append({
                    "id": max_id,
                    "name": name,
                    "panorama": url
                })
    
    updated_data = {
        "title": request.form.get("title"),
        "address": request.form.get("address"),
        "price": request.form.get("price"),
        "beds": request.form.get("beds"),
        "baths": request.form.get("baths"),
        "sqft": request.form.get("sqft"),
        "description": request.form.get("description"),
        "image": gallery[0],
        "gallery": gallery,
        "status": request.form.get("status"),
        "tour": {
            "enabled": enable_tour and len(rooms) > 0,
            "rooms": rooms
        }
    }
    
    supabase.table("listings").update(updated_data).eq("id", lid).execute()
    flash("Listing updated.", "success")
    return redirect(url_for("dashboard") + "#listings")

@app.route("/admin/listing/delete/<int:lid>")
@login_required
def delete_listing(lid):
    supabase.table("listings").delete().eq("id", lid).execute()
    flash("Listing deleted.", "success")
    return redirect(url_for("dashboard") + "#listings")

@app.route("/admin/listing/delete-photo/<int:lid>", methods=["POST"])
@login_required
def delete_listing_photo(lid):
    photo_url = request.form.get("photo_url", "")
    listing = get_listing_by_id(lid)
    
    if listing:
        gallery = listing.get("gallery", [listing.get("image", "")])
        gallery = [u for u in gallery if u != photo_url]
        if not gallery:
            gallery = ["https://images.unsplash.com/photo-1570129477492-45c003edd2be?w=800&q=80"]
        
        supabase.table("listings").update({
            "gallery": gallery,
            "image": gallery[0]
        }).eq("id", lid).execute()
    
    flash("Photo removed.", "success")
    return redirect(url_for("dashboard") + "#listings")

# ---------- admin — testimonials ----------

@app.route("/admin/testimonial/add", methods=["POST"])
@login_required
def add_testimonial():
    testimonial_data = {
        "name": request.form.get("name"),
        "text": request.form.get("text"),
        "rating": int(request.form.get("rating", 5))
    }
    
    supabase.table("testimonials").insert(testimonial_data).execute()
    flash("Testimonial added.", "success")
    return redirect(url_for("dashboard") + "#testimonials")

@app.route("/admin/testimonial/delete/<int:tid>")
@login_required
def delete_testimonial(tid):
    supabase.table("testimonials").delete().eq("id", tid).execute()
    flash("Testimonial deleted.", "success")
    return redirect(url_for("dashboard") + "#testimonials")

# ---------- admin — change password ----------

@app.route("/admin/change-password", methods=["POST"])
@login_required
def change_password():
    admin = get_admin_credentials()
    current = hash_pw(request.form.get("current_password", ""))
    
    if current != admin["password"]:
        flash("Current password is incorrect.", "error")
        return redirect(url_for("dashboard") + "#settings")
    
    new_pw = request.form.get("new_password", "")
    new_hash = hash_pw(new_pw)
    
    supabase.table("admin_users").update({"password": new_hash}).eq("id", admin["id"]).execute()
    flash("Password changed successfully.", "success")
    return redirect(url_for("dashboard") + "#settings")

if __name__ == "__main__":
    print("Realtor Website running at: localhost:5000")
    print("Admin panel at:             http://192.168.1.2:5000/admin")
    print("Default login — username: admin  password: admin123")
    app.run()