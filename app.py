from flask import Flask, render_template, redirect, url_for, request, session, flash, jsonify, send_from_directory
from functools import wraps
import json, os, hashlib, re
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "realtor_secret_key_change_in_production"
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024

DATA_FILE = "data.json"
UPLOAD_FOLDER = "static/uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def save_upload(file, prefix="img"):
    if file and file.filename and allowed_file(file.filename):
        ext = file.filename.rsplit(".", 1)[1].lower()
        fname = f"{prefix}_{datetime.now().strftime("%Y%m%d%H%M%S")}.{ext}"
        file.save(os.path.join(UPLOAD_FOLDER, fname))
        return f"/static/uploads/{fname}"
    return None

# ---------- helpers ----------

def load_data():
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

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
    data = load_data()
    active = [p for p in data["listings"] if p["status"] == "active"]
    sold   = [p for p in data["listings"] if p["status"] == "sold"]
    return render_template("index.html", realtor=data["realtor"],
                           listings=active, sold=sold,
                           testimonials=data["testimonials"])

@app.route("/property/<int:pid>")
def property_detail(pid):
    data = load_data()
    prop = next((p for p in data["listings"] if p["id"] == pid), None)
    if not prop:
        return redirect(url_for("index"))
    related = [p for p in data["listings"] if p["id"] != pid and p["status"] == "active"][:3]
    return render_template("property.html", property=prop, realtor=data["realtor"], related=related)


@app.route("/listings")
def listings_page():
    data = load_data()
    active = [p for p in data["listings"] if p["status"] == "active"]
    sold   = [p for p in data["listings"] if p["status"] == "sold"]
    # Filter params
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")
    beds      = request.args.get("beds", "")
    sort      = request.args.get("sort", "newest")
    ptype     = request.args.get("type", "all")

    def price_val(p_str):
        if not p_str: return 0
        digits = re.sub(r"[^0-9]", "", str(p_str))
        return int(digits) if digits else 0

    if beds:
        try: active = [p for p in active if int(p.get("beds","0")) >= int(beds)]
        except: pass
    if min_price:
        try: active = [p for p in active if price_val(p.get("price","0")) >= int(min_price)]
        except: pass
    if max_price:
        try: active = [p for p in active if price_val(p.get("price","0")) <= int(max_price)]
        except: pass

    if sort == "price_asc":
        active.sort(key=lambda p: price_val(p.get("price","0")))
    elif sort == "price_desc":
        active.sort(key=lambda p: price_val(p.get("price","0")), reverse=True)

    return render_template("listings.html", realtor=data["realtor"],
                           listings=active, sold=sold,
                           total=len(active), filters=request.args)

@app.route("/contact", methods=["POST"])
def contact():
    data = load_data()
    data["inquiries"].append({
        "id": len(data["inquiries"]) + 1,
        "name": request.form.get("name"),
        "email": request.form.get("email"),
        "phone": request.form.get("phone", ""),
        "message": request.form.get("message"),
        "date": datetime.now().strftime("%b %d, %Y")
    })
    save_data(data)
    flash("Thanks! We'll be in touch soon.", "success")
    return redirect(url_for("index") + "#contact")

# ---------- admin auth ----------

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        data = load_data()
        pw = hash_pw(request.form.get("password", ""))
        if request.form.get("username") == data["admin"]["username"] and pw == data["admin"]["password"]:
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
    data = load_data()
    active = [p for p in data["listings"] if p["status"] == "active"]
    sold   = [p for p in data["listings"] if p["status"] == "sold"]
    return render_template("dashboard.html", realtor=data["realtor"],
                           listings=data["listings"], active=active,
                           sold=sold, testimonials=data["testimonials"],
                           inquiries=data["inquiries"])

# ---------- admin — realtor profile ----------

@app.route("/admin/profile", methods=["POST"])
@login_required
def update_profile():
    data = load_data()
    data["realtor"].update({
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
    })
    # Handle hero background image
    hero_url = request.form.get("hero_bg_url", "").strip()
    hero_file = request.files.get("hero_bg_file")
    uploaded = save_upload(hero_file, "hero")
    if uploaded:
        data["realtor"]["hero_bg"] = uploaded
    elif hero_url:
        data["realtor"]["hero_bg"] = hero_url

    # Handle realtor photo
    photo_url = request.form.get("photo_url", "").strip()
    photo_file = request.files.get("photo_file")
    uploaded_photo = save_upload(photo_file, "photo")
    if uploaded_photo:
        data["realtor"]["photo"] = uploaded_photo
    elif photo_url:
        data["realtor"]["photo"] = photo_url

    save_data(data)
    flash("Profile updated.", "success")
    return redirect(url_for("dashboard") + "#profile")

# ---------- admin — listings ----------

@app.route("/admin/listing/add", methods=["POST"])
@login_required
def add_listing():
    data = load_data()
    # Handle multiple photo uploads
    gallery = []
    for f_obj in request.files.getlist("gallery_files"):
        url = save_upload(f_obj, "listing")
        if url:
            gallery.append(url)
    # Also accept extra URL fields
    for url in request.form.getlist("gallery_url"):
        url = url.strip()
        if url:
            gallery.append(url)
    # Single image fallback
    single_file = request.files.get("image_file")
    single_uploaded = save_upload(single_file, "listing")
    single_url = single_uploaded or request.form.get("image", "").strip()
    if single_url and single_url not in gallery:
        gallery.insert(0, single_url)
    if not gallery:
        gallery = ["https://images.unsplash.com/photo-1570129477492-45c003edd2be?w=800&q=80"]
    listing = {
        "id": max((p["id"] for p in data["listings"]), default=0) + 1,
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
    data["listings"].append(listing)
    save_data(data)
    flash("Listing added.", "success")
    return redirect(url_for("dashboard") + "#listings")

@app.route("/admin/listing/edit/<int:lid>", methods=["POST"])
@login_required
def edit_listing(lid):
    data = load_data()
    for p in data["listings"]:
        if p["id"] == lid:
            # Start from existing gallery, remove deleted ones
            keep = request.form.getlist("keep_photo")
            gallery = [u for u in p.get("gallery", [p.get("image","")]) if u in keep]
            # Add newly uploaded files
            for f_obj in request.files.getlist("gallery_files"):
                url = save_upload(f_obj, "listing")
                if url:
                    gallery.append(url)
            # Add new URLs
            for url in request.form.getlist("gallery_url"):
                url = url.strip()
                if url and url not in gallery:
                    gallery.append(url)
            if not gallery:
                gallery = [p.get("image", "https://images.unsplash.com/photo-1570129477492-45c003edd2be?w=800&q=80")]
            p.update({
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
            })
            # Handle multi-room tour
            enable_tour = "enable_tour" in request.form

            # Start with existing rooms that should be kept
            keep_room_ids = request.form.getlist("keep_room_id")
            keep_room_ids = [int(rid) for rid in keep_room_ids if rid]
            existing_rooms = p["tour"].get("rooms", [])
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
                    url = save_upload(file_obj, "tour_panorama")
                    if url:
                        max_id += 1
                        rooms.append({
                            "id": max_id,
                            "name": name,
                            "panorama": url
                        })

            # Update tour
            p["tour"]["enabled"] = enable_tour and len(rooms) > 0
            p["tour"]["rooms"] = rooms
            break
    save_data(data)
    flash("Listing updated.", "success")
    return redirect(url_for("dashboard") + "#listings")

@app.route("/admin/listing/delete/<int:lid>")
@login_required
def delete_listing(lid):
    data = load_data()
    data["listings"] = [p for p in data["listings"] if p["id"] != lid]
    save_data(data)
    flash("Listing deleted.", "success")
    return redirect(url_for("dashboard") + "#listings")


@app.route("/admin/listing/delete-photo/<int:lid>", methods=["POST"])
@login_required
def delete_listing_photo(lid):
    data = load_data()
    photo_url = request.form.get("photo_url", "")
    for p in data["listings"]:
        if p["id"] == lid:
            gallery = p.get("gallery", [p.get("image", "")])
            gallery = [u for u in gallery if u != photo_url]
            if not gallery:
                gallery = ["https://images.unsplash.com/photo-1570129477492-45c003edd2be?w=800&q=80"]
            p["gallery"] = gallery
            p["image"] = gallery[0]
            break
    save_data(data)
    flash("Photo removed.", "success")
    return redirect(url_for("dashboard") + "#listings")

# ---------- admin — testimonials ----------

@app.route("/admin/testimonial/add", methods=["POST"])
@login_required
def add_testimonial():
    data = load_data()
    data["testimonials"].append({
        "id": max((t["id"] for t in data["testimonials"]), default=0) + 1,
        "name": request.form.get("name"),
        "text": request.form.get("text"),
        "rating": int(request.form.get("rating", 5))
    })
    save_data(data)
    flash("Testimonial added.", "success")
    return redirect(url_for("dashboard") + "#testimonials")

@app.route("/admin/testimonial/delete/<int:tid>")
@login_required
def delete_testimonial(tid):
    data = load_data()
    data["testimonials"] = [t for t in data["testimonials"] if t["id"] != tid]
    save_data(data)
    flash("Testimonial deleted.", "success")
    return redirect(url_for("dashboard") + "#testimonials")

# ---------- admin — change password ----------

@app.route("/admin/change-password", methods=["POST"])
@login_required
def change_password():
    data = load_data()
    current = hash_pw(request.form.get("current_password", ""))
    if current != data["admin"]["password"]:
        flash("Current password is incorrect.", "error")
        return redirect(url_for("dashboard") + "#settings")
    new_pw = request.form.get("new_password", "")
    data["admin"]["password"] = hash_pw(new_pw)
    save_data(data)
    flash("Password changed successfully.", "success")
    return redirect(url_for("dashboard") + "#settings")

if __name__ == "__main__":
    print("Realtor Website running at: http://192.168.1.2:5000")
    print("Admin panel at:             http://192.168.1.2:5000/admin")
    print("Default login — username: admin  password: admin123")
    app.run(host="192.168.1.2", port=5000,)