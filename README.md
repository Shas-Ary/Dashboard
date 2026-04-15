# Luxury Realtor Website — Flask App

A full professional realtor website with a dark luxury theme and a complete admin dashboard.

## Project Structure
```
realtor/
├── app.py           ← Main Flask application
├── data.json        ← All content (listings, profile, testimonials, inquiries)
├── requirements.txt
└── templates/
    ├── index.html   ← Public-facing website
    ├── login.html   ← Admin login page
    └── dashboard.html ← Admin dashboard
```

## How to Run

### 1. Install Flask
```
pip install flask
```

### 2. Run the app
```
python app.py
```

### 3. Open in browser
- **Public website:** http://localhost:5000
- **Admin panel:**    http://localhost:5000/admin

## Default Admin Login
- **Username:** admin
- **Password:** admin123

> Change your password immediately after first login via Admin → Settings.

## What the Realtor Can Edit (from Admin Panel)
- ✅ Personal profile (name, bio, phone, email, license, stats)
- ✅ Add / Edit / Delete property listings
- ✅ Mark listings as Active or Sold
- ✅ Add / Delete client testimonials
- ✅ View all contact form inquiries
- ✅ Change admin password

## Hosting
To deploy online, see:
- **PythonAnywhere** (easiest — free tier available)
- **Render.com** (free, connect GitHub repo)
- **Railway.app** (fast, free to start)
