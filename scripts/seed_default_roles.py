# scripts/seed_default_roles.py
import sys
import os

# Add parent directory to path so we can import from app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app, db
from models.company import Company
from models.role import Role, RolePermission
from constants.permissions import ALL_PERMISSIONS

def seed_default_company_roles(company_id):
    """
    Seeds default roles (ADMIN, HR, MANAGER, EMPLOYEE) and their default permissions
    for a specific company.
    """
    # 1. Define default role structures
    default_roles = {
        'ADMIN': {
            'description': 'Full administrative control over company HR settings, users, and payroll.',
            'perms': ALL_PERMISSIONS
        },
        'HR': {
            'description': 'Manages employee onboarding, profiles, training, and attendance.',
            'perms': [
                # Dashboard
                'DASHBOARD_VIEW',
                # Employees
                'EMPLOYEES_VIEW', 'EMPLOYEES_CREATE', 'EMPLOYEES_EDIT', 'EMPLOYEES_DELETE', 'EMPLOYEES_EXPORT',
                # Attendance
                'ATTENDANCE_VIEW', 'ATTENDANCE_CREATE', 'ATTENDANCE_EDIT', 'ATTENDANCE_EXPORT',
                # Requests
                'REQUESTS_VIEW', 'REQUESTS_CREATE', 'REQUESTS_EDIT', 'REQUESTS_EXPORT',
                # Onboarding
                'ONBOARDING_VIEW', 'ONBOARDING_CREATE', 'ONBOARDING_EDIT', 'ONBOARDING_DELETE',
                # Documents
                'DOCUMENTS_VIEW', 'DOCUMENTS_CREATE', 'DOCUMENTS_EDIT', 'DOCUMENTS_DELETE',
                # Recruitment
                'RECRUITMENT_VIEW', 'RECRUITMENT_CREATE', 'RECRUITMENT_EDIT', 'RECRUITMENT_DELETE'
            ]
        },
        'MANAGER': {
            'description': 'Oversees team requests, shift delegation, and department activities.',
            'perms': [
                # Dashboard
                'DASHBOARD_VIEW',
                # My Team
                'MY_TEAM_VIEW', 'MY_TEAM_CREATE', 'MY_TEAM_EDIT', 'MY_TEAM_EXPORT',
                # Employees (view only)
                'EMPLOYEES_VIEW',
                # Attendance
                'ATTENDANCE_VIEW',
                # Requests (view and edit/approve)
                'REQUESTS_VIEW', 'REQUESTS_EDIT'
            ]
        },
        'EMPLOYEE': {
            'description': 'Regular employee profile access, punch-in, leaves, and documents.',
            'perms': [
                # Dashboard
                'DASHBOARD_VIEW',
                # Attendance (Punch-in and view own)
                'ATTENDANCE_VIEW', 'ATTENDANCE_CREATE',
                # Requests (Request leaves/wfh and view own)
                'REQUESTS_VIEW', 'REQUESTS_CREATE',
                # Documents (View own payslips/forms)
                'DOCUMENTS_VIEW'
            ]
        }
    }
    
    # 2. Insert into Database
    for role_name, config in default_roles.items():
        # Check if role already exists for this company
        existing = Role.query.filter_by(name=role_name, company_id=company_id).first()
        if not existing:
            role = Role(
                name=role_name,
                description=config['description'],
                company_id=company_id
            )
            db.session.add(role)
            db.session.flush() # Get role ID
            
            for perm in config['perms']:
                rp = RolePermission(
                    role_id=role.id,
                    permission_code=perm
                )
                db.session.add(rp)
            print(f"  Created default role: {role_name}")
        else:
            print(f"  Role {role_name} already exists. Skipping.")

def seed_all_companies():
    print("Starting default roles seeding script...")
    with app.app_context():
        companies = Company.query.all()
        if not companies:
            print("No companies found in database to seed roles for.")
            return
            
        print(f"Found {len(companies)} companies in database.")
        for company in companies:
            print(f"Seeding roles for Company ID: {company.id} ({company.company_name})...")
            seed_default_company_roles(company.id)
            
        db.session.commit()
        print("Default roles seeding completed successfully!")

if __name__ == '__main__':
    seed_all_companies()
