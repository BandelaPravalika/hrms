# scripts/seed_all_permissions.py
import sys
import os

# Add parent directory to path so we can import from app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app, db
from models.permission import Permission
from constants.permissions import MODULES, ACTIONS, get_permission_code

def seed_permissions():
    print("Starting seeding of permissions table...")
    with app.app_context():
        # Ensure table exists
        db.create_all()
        
        seeded_count = 0
        skipped_count = 0
        
        for module in MODULES:
            for action in ACTIONS:
                code = get_permission_code(module, action)
                description = f"Allows a user to {action.lower()} in the {module} module."
                
                # Check if it already exists
                existing = Permission.query.filter_by(permission_code=code).first()
                if not existing:
                    new_perm = Permission(
                        permission_code=code,
                        description=description,
                        module=module
                    )
                    db.session.add(new_perm)
                    seeded_count += 1
                else:
                    skipped_count += 1
        
        if seeded_count > 0:
            db.session.commit()
            print("Seeding completed successfully!")
            print(f"New permissions seeded: {seeded_count}")
            print(f"Existing permissions skipped: {skipped_count}")
        else:
            print("All permissions are already seeded in the database. No changes made.")

if __name__ == '__main__':
    seed_permissions()
