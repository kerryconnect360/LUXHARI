import os
import hashlib
from datetime import timedelta
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

load_dotenv()

db = SQLAlchemy()


def create_app():
    app = Flask(__name__, instance_relative_config=True, static_folder='static')
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(os.path.join(app.root_path, '..', 'uploads'), exist_ok=True)

    # No extra SECRET_KEY environment variable is required. A stable key is derived
    # from the existing admin environment values so login sessions survive Render restarts.
    username = os.getenv('USER_NAME', 'admin')
    password = os.getenv('USER_PASSWORD', 'change-this-password')
    app.config['SECRET_KEY'] = hashlib.sha256(f'{username}::{password}::LUXHARI'.encode()).hexdigest()
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    # Render serves the live site over HTTPS; secure cookies keep the admin session reliable.
    # For local HTTP development, set LUXHARI_LOCAL_HTTP=1 to disable the secure flag.
    app.config['SESSION_COOKIE_SECURE'] = os.getenv('LUXHARI_LOCAL_HTTP', '').strip() != '1'
    database_url = os.getenv('DATABASE_URL')
    if database_url and database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url or 'sqlite:///' + os.path.join(app.instance_path, 'luxhari.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.abspath(os.path.join(app.root_path, '..', 'uploads'))
    app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024

    db.init_app(app)

    from .routes import public_bp, admin_bp
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')

    with app.app_context():
        from .models import Setting
        db.create_all()
        defaults = {
            'site_name': 'LUXHARI',
            'tagline': 'Wear what inspires you.',
            'business_phone': '',
            'whatsapp': '254757817361',
            'contact_email': '',
            'delivery_text': 'Delivery options and timing are confirmed after checkout.',
            'payment_instructions': 'Make your payment using the details shown below, then enter your payment reference.',
            'payment_image': '',
            'logo': '',
            'categories_enabled': 'School Uniforms,Suits & Tailoring,Beauty & Care,Clothing,Brands / Collections,Materials,On Model,Home & Living,Accessories,Inspiration',
        }
        for key, value in defaults.items():
            if not Setting.query.filter_by(key=key).first():
                db.session.add(Setting(key=key, value=value))
        whatsapp_setting = Setting.query.filter_by(key='whatsapp').first()
        if whatsapp_setting and not whatsapp_setting.value.strip():
            whatsapp_setting.value = '254757817361'
        category_setting = Setting.query.filter_by(key='categories_enabled').first()
        if category_setting:
            current_categories = [x.strip() for x in category_setting.value.split(',') if x.strip()]
            for new_category in ['School Uniforms', 'Suits & Tailoring', 'Beauty & Care']:
                if new_category not in current_categories: current_categories.insert(0, new_category)
            category_setting.value = ','.join(current_categories)
        from .seed_catalog import ensure_starter_catalog, refresh_starter_model_images
        ensure_starter_catalog()
        refresh_starter_model_images()
        # Replace the conspicuous starter pink mini-dress looks with calmer, real-model editorial references.
        from .models import Product
        editorial_replacements = {
            'Look 05 — Rose Evening': ('Look 05 — Ivory Atelier', 'https://images.pexels.com/photos/30879203/pexels-photo-30879203.jpeg?auto=compress&cs=tinysrgb&w=1200'),
            'Look 07 — Statement Pink': ('Look 07 — Quiet Blue', 'https://images.pexels.com/photos/35644501/pexels-photo-35644501.jpeg?auto=compress&cs=tinysrgb&w=1200'),
        }
        for old_name, (new_name, image_url) in editorial_replacements.items():
            starter_piece = Product.query.filter_by(name=old_name).first()
            if starter_piece and (starter_piece.description or '').startswith('Starter on-model look'):
                starter_piece.name = new_name
                starter_piece.image = image_url
                starter_piece.external_image = image_url
                starter_piece.description = 'Editorial starter look photographed on a real fashion model. Confirm the exact garment, styling, size and final price with LUXHARI before ordering.'
        from .models import Advert
        # Seed only the two original starter campaigns. Existing owner-created campaigns remain untouched.
        if Advert.query.count() == 0:
            db.session.add(Advert(title='Sculpted Form', subtitle='A study in modern tailoring and quiet confidence.', media_file='https://images.pexels.com/photos/30879203/pexels-photo-30879203.jpeg?auto=compress&cs=tinysrgb&w=1800', media_type='image', link_url='/?category=Suits%20%26%20Tailoring', active=True, sort_order=0))
            db.session.add(Advert(title='The Atelier Portrait', subtitle='Distinctive style, considered from every angle.', media_file='https://images.pexels.com/photos/35644501/pexels-photo-35644501.jpeg?auto=compress&cs=tinysrgb&w=1200', media_type='image', link_url='/?category=Clothing', active=True, sort_order=1))
        else:
            starter_one = Advert.query.filter_by(title='The School Uniform Edit').first()
            if starter_one and 'animet.co.ke' in (starter_one.media_file or ''):
                starter_one.title = 'Sculpted Form'
                starter_one.subtitle = 'A study in modern tailoring and quiet confidence.'
                starter_one.media_file = 'https://images.pexels.com/photos/30879203/pexels-photo-30879203.jpeg?auto=compress&cs=tinysrgb&w=1800'
                starter_one.link_url = '/?category=Suits%20%26%20Tailoring'
            starter_two = Advert.query.filter_by(title='Fabric, Form & Tailoring').first()
            if starter_two and 'sahnifabrics.com' in (starter_two.media_file or ''):
                starter_two.title = 'The Atelier Portrait'
                starter_two.subtitle = 'Distinctive style, considered from every angle.'
                starter_two.media_file = 'https://images.pexels.com/photos/35644501/pexels-photo-35644501.jpeg?auto=compress&cs=tinysrgb&w=1200'
                starter_two.link_url = '/?category=Clothing'
            # Refresh only the known generated starter campaign photos; owner uploads remain untouched.
            for starter_ad in Advert.query.filter(Advert.title.in_(['Sculpted Form', 'The Atelier Portrait'])).all():
                media = starter_ad.media_file or ''
                if '30116464' in media:
                    starter_ad.media_file = 'https://images.pexels.com/photos/30879203/pexels-photo-30879203.jpeg?auto=compress&cs=tinysrgb&w=1800'
                elif '28988684' in media:
                    starter_ad.media_file = 'https://images.pexels.com/photos/35644501/pexels-photo-35644501.jpeg?auto=compress&cs=tinysrgb&w=1200'
        db.session.commit()

    @app.context_processor
    def inject_site():
        from .models import Setting
        settings = {s.key: s.value for s in Setting.query.all()}
        enabled = [x.strip() for x in settings.get('categories_enabled', '').split(',') if x.strip()]
        return {'site': settings, 'enabled_categories': enabled}

    return app
