"""
Migration script to transfer data from data.json to Supabase
Run this once to migrate your existing data to Supabase
"""

import json
import os
from supabase import create_client
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("Error: Please set SUPABASE_URL and SUPABASE_KEY in your .env file")
    exit(1)

# Initialize Supabase client
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def migrate_data(json_file="data.json"):
    """Migrate data from JSON file to Supabase"""
    
    if not os.path.exists(json_file):
        print(f"Error: {json_file} not found")
        return
    
    print(f"Loading data from {json_file}...")
    with open(json_file, "r") as f:
        data = json.load(f)
    
    print("\n=== Starting Migration ===\n")
    
    # 1. Migrate Realtor Profile
    print("1. Migrating realtor profile...")
    try:
        realtor = data.get("realtor", {})
        if realtor:
            # Remove 'id' if it exists, as it will be auto-generated
            realtor_copy = realtor.copy()
            realtor_copy.pop('id', None)
            
            result = supabase.table("realtor_profile").insert(realtor_copy).execute()
            print(f"   ✓ Realtor profile migrated: {realtor.get('name', 'Unknown')}")
        else:
            print("   ⚠ No realtor profile found in data.json")
    except Exception as e:
        print(f"   ✗ Error migrating realtor profile: {e}")
    
    # 2. Migrate Listings
    print("\n2. Migrating listings...")
    listings = data.get("listings", [])
    if listings:
        for idx, listing in enumerate(listings, 1):
            try:
                # Remove 'id' to let database auto-generate
                listing_copy = listing.copy()
                listing_copy.pop('id', None)
                
                result = supabase.table("listings").insert(listing_copy).execute()
                print(f"   ✓ Listing {idx}/{len(listings)}: {listing.get('title', 'Untitled')}")
            except Exception as e:
                print(f"   ✗ Error migrating listing '{listing.get('title', 'Untitled')}': {e}")
    else:
        print("   ⚠ No listings found in data.json")
    
    # 3. Migrate Testimonials
    print("\n3. Migrating testimonials...")
    testimonials = data.get("testimonials", [])
    if testimonials:
        for idx, testimonial in enumerate(testimonials, 1):
            try:
                # Remove 'id' to let database auto-generate
                testimonial_copy = testimonial.copy()
                testimonial_copy.pop('id', None)
                
                result = supabase.table("testimonials").insert(testimonial_copy).execute()
                print(f"   ✓ Testimonial {idx}/{len(testimonials)}: {testimonial.get('name', 'Anonymous')}")
            except Exception as e:
                print(f"   ✗ Error migrating testimonial '{testimonial.get('name', 'Anonymous')}': {e}")
    else:
        print("   ⚠ No testimonials found in data.json")
    
    # 4. Migrate Inquiries
    print("\n4. Migrating inquiries...")
    inquiries = data.get("inquiries", [])
    if inquiries:
        for idx, inquiry in enumerate(inquiries, 1):
            try:
                # Remove 'id' to let database auto-generate
                inquiry_copy = inquiry.copy()
                inquiry_copy.pop('id', None)
                
                result = supabase.table("inquiries").insert(inquiry_copy).execute()
                print(f"   ✓ Inquiry {idx}/{len(inquiries)}: {inquiry.get('name', 'Anonymous')}")
            except Exception as e:
                print(f"   ✗ Error migrating inquiry '{inquiry.get('name', 'Anonymous')}': {e}")
    else:
        print("   ⚠ No inquiries found in data.json")
    
    # 5. Migrate Admin Credentials (optional - default already exists)
    print("\n5. Checking admin credentials...")
    admin = data.get("admin", {})
    if admin and admin.get("username") != "admin":
        try:
            # Update the default admin user
            result = supabase.table("admin_users").update({
                "username": admin["username"],
                "password": admin["password"]
            }).eq("username", "admin").execute()
            print(f"   ✓ Admin credentials updated: {admin.get('username')}")
        except Exception as e:
            print(f"   ✗ Error updating admin credentials: {e}")
    else:
        print("   ℹ Using default admin credentials (admin/admin123)")
    
    print("\n=== Migration Complete ===")
    print("\nNext steps:")
    print("1. Verify data in your Supabase dashboard")
    print("2. Test the application")
    print("3. Change admin password if needed")
    print("4. Backup and remove data.json if everything looks good")

def verify_migration():
    """Verify the migrated data"""
    print("\n=== Verifying Migration ===\n")
    
    try:
        # Check realtor profile
        realtor = supabase.table("realtor_profile").select("*").execute()
        print(f"Realtor profiles: {len(realtor.data)}")
        
        # Check listings
        listings = supabase.table("listings").select("id").execute()
        print(f"Listings: {len(listings.data)}")
        
        # Check testimonials
        testimonials = supabase.table("testimonials").select("id").execute()
        print(f"Testimonials: {len(testimonials.data)}")
        
        # Check inquiries
        inquiries = supabase.table("inquiries").select("id").execute()
        print(f"Inquiries: {len(inquiries.data)}")
        
        print("\n✓ Migration verification complete")
        
    except Exception as e:
        print(f"Error during verification: {e}")

if __name__ == "__main__":
    import sys
    
    print("╔════════════════════════════════════════════════════════════╗")
    print("║        Realtor Website - Data Migration Tool              ║")
    print("║           From data.json to Supabase                       ║")
    print("╚════════════════════════════════════════════════════════════╝")
    print()
    
    # Check if data.json exists
    if not os.path.exists("data.json"):
        print("Error: data.json not found in current directory")
        print("Please make sure data.json exists before running migration")
        exit(1)
    
    # Confirm before proceeding
    print("⚠ Warning: This will insert data from data.json into your Supabase database")
    print("⚠ Make sure you have:")
    print("  1. Created the database tables (run supabase_schema.sql)")
    print("  2. Set up your .env file with Supabase credentials")
    print("  3. Created the realtor-uploads storage bucket")
    print()
    
    response = input("Do you want to proceed? (yes/no): ").strip().lower()
    
    if response == "yes":
        migrate_data()
        
        print()
        verify = input("\nDo you want to verify the migration? (yes/no): ").strip().lower()
        if verify == "yes":
            verify_migration()
    else:
        print("Migration cancelled")