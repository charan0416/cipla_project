# app/commands.py
import click
from flask.cli import with_appcontext
from .extensions import db
from .models import User

@click.command('init-db')
@with_appcontext
def init_db_command():
    """Creates all database tables and the default superadmin account."""
    click.echo("Creating all database tables...")
    db.create_all()

    if not User.query.filter_by(username='superadmin').first():
        admin = User(username='superadmin', role='superadmin', display_name='Super Administrator')
        admin.set_password('adminpass')
        db.session.add(admin)
        db.session.commit()
        click.echo("✅ Created default superadmin user (superadmin/adminpass).")
    else:
        click.echo("ℹ️ Superadmin user already exists.")
    click.echo("Database initialization complete.")

@click.command('seed-managers')
@with_appcontext
def seed_managers_command():
    """Seeds the database with the provided list of managers."""
    # NOTE: This is the full list from your original file.
    manager_data = [
        ('77245', 'Ritesh Singh .'), ('25749', 'Kundan Kumar'), ('161801', 'Pankaj Kumar'), ('131894', 'Rajesh Ranjan'),
        ('138754', 'Jitender Kumar Singh'), ('159625', 'Boby Dayal Rao'), ('166526', 'Milan Kumar Sahoo'), ('163424', 'Kunal Kumar'),
        ('159205', 'Oendrila Dhara'), ('166524', 'Shilajit Saha'), ('168320', 'Vaibhav Ghosh'), ('163397', 'Puspita Mukherjee'),
        ('171391', 'Bikash Talukdar'), ('168637', 'Surajit Bezbaruah'), ('167374', 'Subhajit Das'), ('24677', 'Dhaneesh Nautiyal'),
        ('135187', 'Manish Kumar'), ('118468', 'Kalwant Singh'), ('148599', 'Ram Varan'), ('109086', 'Sudhir Verma'),
        ('155754', 'Rajguru Tiwari'), ('151850', 'Manish Kumar'), ('170055', 'Shivam Verma'), ('160644', 'Nimisha .'),
        ('155906', 'Rishabh Gupta'), ('166912', 'Aman Saxena'), ('162357', 'Naveen Kumar'), ('77229', 'Animesh Kathuria .'),
        ('122424', 'Tarun Gupta'), ('167078', 'Manish Kumar Prajapati'), ('167384', 'Himanshu Sharma'), ('168405', 'Atishey Jain'),
        ('145442', 'Peeyush Mishra'), ('117910', 'Lov Kumar Kunal'), ('153254', 'Samir Kumar'), ('135730', 'Amit Kumar'),
        ('55839', 'Kurban Ali'), ('155907', 'Vishal Sharma'), ('167939', 'Abhishek Kapoor'), ('155185', 'Himanshu .'),
        ('172154', 'Anirudh Sharma'), ('117443', 'Abdul Halim Khan'), ('111747', 'Chandra Prakash Pathak'), ('170522', 'Deepak Tiwari'),
        ('165192', 'Dev Raj'), ('163489', 'Jitendra Kumar Saini'), ('167381', 'Pradip PARMAR Parmar'), ('161183', 'Vishal Pratap Singh'),
        ('169002', 'Sandeep Yadav'), ('164598', 'Ranu Patel'), ('120219', 'Bharat Bhagvanbhai Gamot'), ('118462', 'Asaraf Mahamad Parmar'),
        ('154173', 'Harshkumar Patel'), ('155913', 'Patel Ravikumar Mahendrabhai'), ('169428', 'Akhilesh Singh'), ('170590', 'Sagar Tiwari'),
        ('169723', 'Patil Shubham Ashok'), ('170937', 'Shefali Jignesh Patel'), ('166516', 'Deepak Uddhav Khandare'), ('169635', 'Pavan Ganesh Padol'),
        ('162327', 'Pushpendra Kumar Rajak'), ('172568', 'Kundan Rathod'), ('172598', 'Swapnil'), ('170053', 'Jaykisan Shyamrao Hedau'),
        ('169776', 'Chandrashekhar Subhash Chaudhri'), ('159607', 'Sachin Kumbhkar'), ('168099', 'Ponnuru Jamal Kumar'), ('101353', 'Rakshith A R'),
        ('166625', 'T Ashok Kumar'), ('154185', 'G N Sathish'), ('172169', 'Md Swael Uddin'), ('167359', 'Bharath Kumar C S'),
        ('167617', 'Sagar K'), ('153797', 'Abbutalib Abdulrazaknavar'), ('165357', 'Siddela Sampath'), ('167129', 'Ettadi Karunakar Reddy'),
        ('167811', 'Kurra Anil Kumar'), ('149314', 'Mohd Aijaz Hussain'), ('151941', 'Chenchu Narender'), ('123097', 'Mantha Deepak'),
        ('166898', 'Gattem Venkata Saikrishna'), ('145370', 'Mohammed Javed'), ('171443', 'Kosireddi Nageswara Rao'), ('166772', 'Chakali Vikram Maha Raj'),
        ('129124', 'Deepak Gopinath'), ('167177', 'Pratheesh A P'), ('151003', 'Anandhu Joseph'), ('161688', 'Chandru Prakash'),
        ('166821', 'Abhishek Vijay B'), ('166766', 'Shrisha P'), ('140908', 'Sohil Sangoi'), ('169712', 'Mohammed Siddiq'),
        ('167871', 'Thangapandi S'), ('161167', 'N Vasanth Kumar'), ('167873', 'Jayalingam Rajendran'), ('147696', 'Barathirajan M'),
        ('158458', 'Shuaib Liyakath ali'), ('153514', 'Mathan Pannerselvam'), ('168515', 'Tamilarasan Sankarraj'), ('166786', 'Subasurya Venkatachalam'),
        ('159284', 'Santhoshkumar Kannan'), ('172417', 'Shivkumar'),
    ]

    new_count = 0
    updated_count = 0
    for emp_code, display_name in manager_data:
        username = emp_code.strip()
        user = User.query.filter_by(username=username).first()
        if not user:
            manager = User(username=username, display_name=display_name.strip(), role='manager')
            manager.set_password(username) # Set initial password to be the same as username
            db.session.add(manager)
            new_count += 1
        else:
            # Optionally update display names if they change
            if user.display_name != display_name.strip():
                user.display_name = display_name.strip()
                updated_count += 1

    db.session.commit()
    if new_count > 0:
        click.echo(f"✅ Seeded {new_count} new managers.")
    if updated_count > 0:
        click.echo(f"ℹ️ Updated display names for {updated_count} existing managers.")
    click.echo(f"Verified a total of {len(manager_data)} managers.")